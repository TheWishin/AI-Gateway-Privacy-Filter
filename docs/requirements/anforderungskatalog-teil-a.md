# Anforderungskatalog Teil A — Produkt, Privacy/Policy Engine, Security, Persistenz, API

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Requirements Engineer · Bezug: Master-Spezifikation v0.2

## 0. Zweck, Abgrenzung und Lesehilfe

Dieses Dokument ist Teil A der Software Requirements Specification für **Gateway AI**. Es zerlegt die normativen Aussagen des Kopfteils (Auftrag, Verwendung, Änderung zu v0.1, Verbindliche Leitplanken, Entscheidungen des Auftraggebers) und der Kapitel 01 bis 06 der Master-Spezifikation v0.2 in atomare, prüfbare Anforderungen. Kapitel 07 bis 12 (UX, Infrastruktur, Compliance, QA, Roadmap, Prozess) behandelt Teil B (Track re-b); hier wird darauf nur verwiesen.

Arbeitsregeln dieses Katalogs:

- **Nichts erfunden:** Jede Anforderung stützt sich auf eine Spec-Stelle (Spalte Quelle). Wo die Spec unklar ist, wurde möglichst wörtlich formuliert und in der Bemerkung `unklar -> GAP` gesetzt; Details in Kapitel 10.
- **Prioritätsregel (strikt aus der Spec):** (1) Anforderungen, die P01 bis P11 umsetzen, erben die Priorität der P-Tabelle. (2) Leitplanken, §04 und Fail-closed-Aussagen sind immer `Must`. (3) Als «Vorschlag», «Startwert», «optional», «illustrativ» oder «nach Bedarf» markierte Aussagen sind `Should`; bei Startwerten für Limits und Aufbewahrungsfristen ist die Kontrolle selbst `Must` und nur der Zahlenwert ein Vorschlag (Bemerkung «Startlimit» bzw. «Startvorschlag»), und eine Auflage, die eine optionale Variante an eine ADR bindet, ist `Must`. (4) «Später», «nach MVP» und P11 sind `Later`. (5) Übrige normative MVP-Aussagen der §02 bis §06 ohne Marker sind `Must`, weil sie Must-Funktionen P01 bis P09 konkretisieren.
- **Release** ist ein Vorschlag: das Release, in dem die Anforderung erstmals nachgewiesen sein muss; danach gilt sie dauerhaft. R0.1 Fundament, R0.2 Privacy-Kern, R0.3 Gateway-E2E, R0.4 UI, R0.5 Betrieb/RC, R1.0 Pilot, Später.
- **Verifikation:** Test-IDs T01 bis T20 aus Master v0.2 §10 Testmatrix; sonst Testart (Unit, Integration, E2E, Security-Fixture, Review, Analyse).
- **Zuordnung §02:** Für §02 (Architektur) ist kein eigener Präfix vorgesehen. Die Aussagen sind fachlich verteilt: Architektur/Stack/ADRs nach `CON-`, Request Lifecycle nach `API-`/`PRV-`/`SEC-`, Trust Boundaries nach `SEC-`.
- **Umfang:** Die atomare Zerlegung ergibt eine Zeile je Anforderung; das Dokument ist deshalb bewusst lang. Fliesstext ist auf das Nötige beschränkt.
- **Öffentliches Repo:** Preis-, Pilot- und Wettbewerbsdetails aus §01 (Discovery, Kommerzielle Hypothese) sind hier nur neutral referenziert («internes Dokument, nicht im Repo»).

### Quellenkürzel (Spalte Quelle)

Jedes Kürzel steht für «Master v0.2 <Abschnitt>».

| Kürzel | Spec-Stelle | Kürzel | Spec-Stelle |
|---|---|---|---|
| K-Auftrag | Kopfteil, Auftrag | §03 DK | §03 Datenklassen und Standardregeln |
| K-Verw | Kopfteil, Verwendung dieser Master-Datei | §03 Cls | §03 Lokaler KI-Classifier (Einleitung) |
| K-Änd | Kopfteil, Änderung zur Version 0.1 | §03 Port | §03 Detector-Port inkl. Modellresultat |
| K-LP1 … K-LP7 | Kopfteil, Verbindliche Leitplanken (Aufzählungspunkt 1 bis 7) | §03 Strat | §03 Verarbeitungsstrategie inkl. Systemprompt-Absatz |
| K-Entsch | Kopfteil, Entscheidungen des Auftraggebers | §03 MV | §03 Modellvergleich vor Pilot |
| §01 Pos | §01 Problem und Positionierung | §03 Det | §03 Detektion |
| §01 Pers | §01 Zielkunden und Personas | §03 Pol | §03 Policy-Format |
| §01 Disc | §01 Discovery vor Implementierung | §03 Trans | §03 Transformation |
| §01 P01 … P11 | §01 Anforderungen, Zeile Pnn | §03 Out | §03 Output |
| §01 NZ | §01 Nicht-Ziele | §03 FC | §03 Fail closed |
| §01 Komm | §01 Kommerzielle Hypothese | §04 SG | §04 Schutzgüter und Risikotabelle |
| §02 Arch | §02 Architekturentscheidung inkl. Diagramm | §04 Rollen | §04 Rollen und Rechte |
| §02 Stack | §02 Stack-Vorschlag | §04 Auth | §04 Auth und Schlüssel |
| §02 LC1 … LC8 | §02 Request Lifecycle, Schritt 1 bis 8 | §04 Audit | §04 Audit und Fehler |
| §02 TB | §02 Trust Boundaries | §04 IR | §04 Incident Response |
| §02 ADR | §02 ADRs (vor Build) | §04 Grenzen | §04 Grenzen |
| §05 DM | §05 Einleitung und Tabellenentwurf | §06 Allg | §06 Einleitung |
| §05 TE | §05 Tenant Enforcement | §06 DP | §06 Data Plane |
| §05 Ret | §05 Retention | §06 CP | §06 Control Plane |
| | | §06 Err | §06 Fehlervertrag |

## 1. Systemkontext

### 1.1 Akteure und Personas

| Akteur | Herkunft | Ziel / Bedürfnis laut Spec | Systemrolle (§04 Rollen) |
|---|---|---|---|
| IT-Leitung eines Schweizer KMU (20 bis 250 Mitarbeitende) | §01 Pers | Modellzugang, Kosten, Betrieb, Freigaben | Tenant owner (Annahme, Zuordnung in der Spec nicht explizit) |
| Datenschutzverantwortliche | §01 Pers | nachvollziehbare Policies, Datenflüsse, Nachweise, Restrisiken | Policy admin, Freigeber, Auditor (Annahme) |
| Fachmitarbeitende | §01 Pers | Texte zusammenfassen, übersetzen, umformulieren; wenig Reibung | Member (Webchat) |
| Entwickler / interne Anwendung | §01 Pers | kompatible API, klare Fehler, servicebezogene Berechtigungen | Service account (API-Scopes, Modell-Allowlist) |
| Platform operator | §04 Rollen | Infrastruktur, kein standardmässiger Kundendatenzugriff | Platform operator |
| Support | §04 Rollen | zeitlich begrenzter Zugriff mit Kundengenehmigung und Audit, keine Rohtexte | Supportzugriff (keine eigene Dauerrolle) |
| Angreifer (kein Nutzer) | §04 SG | kompromittierte Konten, bösartige Mandanten, manipulierte Providerantworten, Insider, Lieferkette | – (Bedrohungsakteure für das Threat Model) |

### 1.2 Systemgrenze

Innerhalb der Systemgrenze (modularer Monolith, §02 Arch): Webchat und Admin-UI, Data Plane (Text-API), Control Plane (Admin-API), Privacy & Policy Engine (Regelscanner, Detector-Port, Policy-Entscheid, Transformation, Egress-Recheck), Provider Router mit Adaptern, Output Filter, Metadaten-Audit. Ausserhalb der Systemgrenze, aber für den Betrieb vorgesehen: Identity Provider, lokaler Inferenzserver (Klassifizierung; optional getrennt Generierung), PostgreSQL, Redis-kompatibler Zählerdienst (Vorschlag der Spec), Secret Store/KMS, externer LLM-Provider (entfällt im isolierten Betrieb gemäss FR-043), Observability. Jedes dieser Elemente ist ein eigener Vertrauensbereich (§02 TB). Das System kontrolliert nur Verkehr, der tatsächlich durch das Gateway läuft (§01 Pos).

### 1.3 Externe Schnittstellen

| Nr. | Gegenstelle | Richtung | Protokoll / Vertrag laut Spec | Kernauflagen | Offene Entscheidung |
|---|---|---|---|---|---|
| IF-01 | Client: Webchat (Browser) | eingehend | HTTPS (TLS 1.2+), OIDC-Session | keine Tokens im localStorage, CSRF-Schutz, sichere Cookies | Session-Modell, siehe GAP-RA-11 |
| IF-02 | Client: interne Anwendung | eingehend | HTTPS, `Authorization: Bearer <gateway-token>`, `POST /v1/chat/completions` | Tenant nie aus Clientwerten; Limits; striktes Schema | – |
| IF-03 | Identity Provider | ausgehend/Redirect | OIDC Authorization Code + PKCE; Validierung issuer/audience/signature/expiry | keine eigene Passwortauthentisierung; MFA für Admins | IdP-Wahl (ADR-002, K-Entsch) |
| IF-04 | Lokaler Inferenzserver Klassifizierung | ausgehend, nur internes Netz | Detector-Port `LocalClassifier.classify`; Adapter (Entwicklung: Ollama) | fest konfigurierte interne Adresse, kein Egress, keine Tools, gepinnte Versionen/Digests | Modell und Runtime (ADR-003) |
| IF-05 | Lokaler Inferenzserver Generierung (optional) | ausgehend, nur internes Netz | OpenAI-kompatibler Adapter | eigene freigegebene Policy, gleiche Authentisierung und Audit; getrennt vom Classifier konfiguriert | Bereitstellung je Deployment |
| IF-06 | Externer LLM-Provider | ausgehend | OpenAI-kompatibler API-Endpunkt, fester Endpunkt | Allowlist-Payload, keine Redirects, kein Client-URL-Feld, kein Regionswechsel, kein Pass-through-Auth | Provider/Vertrag (ADR-004) |
| IF-07 | PostgreSQL | ausgehend | SQL, RLS mit Tenant-Kontext je Transaktion | keine Textpayloads; getrennte DB-Rollen | DB-Rollenmodell (ADR-005) |
| IF-08 | Zählerdienst (Redis-kompatibel) | ausgehend | Zähler/Rate Limits | keine Promptdaten | Variante ohne Zusatzdienst (Charter H6) |
| IF-09 | Secret Store / KMS | ausgehend | Referenzen `secret_ref`; Provider-Secrets write-only | KMS-gestützte Verschlüsselung, Least Privilege, Rotation | Produktwahl (ADR-007) |
| IF-10 | Observability | ausgehend | OpenTelemetry mit Metadaten-Allowlist | keine Inhalte, keine externe Telemetrie | Details in Teil B (§08) |
| IF-11 | Getrennter Audit-Export-Speicher | ausgehend | Export von Audit-Metadaten | kontrollierter Speicher, Integritätscheck | Mechanismus (ADR-006) |

### 1.4 Kontextdiagramm

```mermaid
flowchart LR
  subgraph AKT["Akteure"]
    MEM["Member: Fachmitarbeitende"]
    ADM["Tenant Owner, Policy Admin, Auditor"]
    APP["Interne Anwendung mit Service Account"]
    OPS["Platform Operator, Support"]
  end
  subgraph NET["Deployment-Grenze: privates Netz"]
    subgraph SYS["Systemgrenze Gateway AI"]
      WEB["Webchat und Admin-UI"]
      DP["Data Plane: Text-API"]
      CP["Control Plane: Admin-API"]
      PE["Privacy und Policy Engine"]
      RT["Provider Router und Output Filter"]
      AUD["Metadaten-Audit"]
    end
    CLS["Lokaler Inferenzserver: Klassifizierung"]
    GEN["Lokaler Inferenzserver: Generierung, optional"]
    DB[("PostgreSQL mit RLS")]
    CNT[("Zählerdienst, Redis-kompatibel")]
  end
  IDP["Identity Provider, OIDC"]
  KMS["Secret Store und KMS"]
  EXT["Externer LLM-Provider, OpenAI-kompatibel"]
  OBS["Observability, nur Metadaten"]
  EXP["Getrennter Audit-Export-Speicher"]

  MEM -->|"HTTPS"| WEB
  ADM -->|"HTTPS"| WEB
  APP -->|"HTTPS, Bearer Gateway-Token"| DP
  OPS -.->|"Betrieb, keine Rohinhalte"| OBS
  WEB --> DP
  WEB --> CP
  WEB -.->|"OIDC Code und PKCE"| IDP
  DP -.->|"Token-Validierung"| IDP
  CP -.->|"Token-Validierung"| IDP
  DP --> PE
  CP --> PE
  PE <-->|"nur internes Netz"| CLS
  PE --> RT
  RT -->|"transformierter Text, fester Endpunkt"| EXT
  RT -->|"eigene Policy"| GEN
  RT -->|"secret_ref"| KMS
  DP --> AUD
  PE --> AUD
  RT --> AUD
  AUD --> DB
  CP --> DB
  DP --> CNT
  AUD -.->|"Export"| EXP
  DP -.->|"Metriken, Metadaten-Allowlist"| OBS
```

## 2. Annahmen, Abhängigkeiten und Nicht-Ziele

### 2.1 Annahmen

| ID | Annahme | Quelle | Status |
|---|---|---|---|
| A-01 | Der Produktname lautet «Gateway AI»; die Spec führt ihn noch als offene Entscheidung. | K-Entsch; Team Charter §1 | bestätigt laut Charter (14.12.2026) |
| A-02 | Es ist kein eigenes Modelltraining erforderlich; ein kleines vortrainiertes Modell genügt für die Klassifizierung. | §03 Cls | zu validieren im Local-AI-Spike (T20) |
| A-03 | Die vorhandene Entwicklungsmaschine mit 24 GB VRAM kann als Entwicklungsumgebung dienen, sofern Benchmarks dies bestätigen. | §03 Cls | offen bis Benchmark |
| A-04 | Die Kandidatenmodelle der Spec (Qwen3 4B und 8B, quantisiert) sind in einer öffentlichen Registry verfügbar. Geprüft: Tags `qwen3:4b` und `qwen3:8b` unter https://ollama.com/library/qwen3/tags sowie Lizenz-Tag `apache-2.0` der Model Cards https://huggingface.co/Qwen/Qwen3-4B und https://huggingface.co/Qwen/Qwen3-8B (Abruf 14.12.2026). Lizenz der quantisierten Registry-Artefakte und Eignung sind nicht geprüft. | §02 Stack; §03 Cls | teilweise verifiziert; Lizenzprüfung durch Track Supply-Chain |
| A-05 | Die Personas der Spec lassen sich wie in 1.1 auf die Rollen aus §04 abbilden. | §01 Pers; §04 Rollen | Annahme des Requirements Engineers, vom Auftraggeber zu bestätigen |
| A-06 | Preise, Pakete und Pilotziele sind unvalidierte Annahmen (Werte: internes Dokument, nicht im Repo). | §01 Komm; §01 Disc | offen |
| A-07 | Retention-Werte (0/90 Tage, 12 Monate, 30 Tage) sind Startvorschläge und werden vertraglich abgestimmt. | §05 Ret | offen |
| A-08 | Limits (max_tokens 2048, 30 Nachrichten, 64 KiB) und Policy-Schwellen sind konfigurierbare Startwerte, die erst nach Benchmark festgelegt werden. | §06 DP; §03 Pol | offen bis Benchmark |
| A-09 | Für Provideradapter folgt dieser Katalog der Spec: zwei Adapter im MVP (FR-028, FR-029), weitere Provider `Later` (FR-051). Eine nach der Spec datierte Ergänzung des Auftraggebers nennt als Ziel die Anbindung mehrerer Anbieter-APIs über ein einheitliches internes Anfrage-/Antwortmodell mit schmalen Adaptern je Anbieter. | §01 P05; §01 P11; Team Charter §9 | Abweichung offen; Entscheid E-13 |

### 2.2 Abhängigkeiten

| ID | Abhängigkeit | Betroffene Anforderungen | Quelle |
|---|---|---|---|
| D-01 | Bestätigung durch den Auftraggeber: Budget, Teamgrösse, Hosting-Anbieter, Identitätsprovider, Pilotkunden, Vertrags- und Preisgestaltung | CON-010, FR-042, SEC-074 | K-Entsch |
| D-02 | ADR-001 bis ADR-008 vor Build | CON-044, CON-045 | §02 ADR |
| D-03 | Modellbenchmark und Lizenzprüfung vor Modellfestlegung | PRV-024, PRV-050 bis PRV-054 | §02 Stack; §03 MV |
| D-04 | Etablierter OIDC-Identity-Provider mit MFA-Fähigkeit | FR-006, SEC-043, SEC-044, SEC-074 | §02 Stack; §04 Auth |
| D-05 | Secret Store/KMS (auch für On-Prem/offline) | SEC-039, SEC-077, SEC-078 | §02 Stack; §04 Auth |
| D-06 | Datenschutz- und Security-Freigabe, bevor nicht synthetische Daten verwendet werden | CON-011 | K-LP7 |
| D-07 | Vertraglich dokumentierte, geprüfte Providerroute, bevor eine externe Route aktiviert wird (Details Teil B, §09) | FR-030, SEC-019 | §02 LC6 |
| D-08 | Unabhängige Prüfung und Pentest vor produktivem Pilot | CON-008, SEC-097 | K-Entsch; §04 Grenzen |
| D-09 | Teil B (Track re-b) für UX (§07), Betrieb (§08), Compliance (§09), QA-Details (§10) | FR-032, PRV-099, SEC-055 bis SEC-060 | Auftrag Track re-a |

### 2.3 Rahmenbedingungen und Nicht-Ziele (CON)

| ID | Anforderung | Quelle | Prio | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| CON-001 | Das Produkt muss als eigenständiges B2B-Produkt bereitgestellt werden. | K-Auftrag | Must | Lieferumfang läuft ohne Trägerprodukt eines Dritten; Scope-Review dokumentiert | Review | R1.0 | «eigenständig» nicht definiert: unklar -> GAP |
| CON-002 | Das Produkt darf kein eigenes LLM sein und muss ohne eigenes Modelltraining auskommen. | K-Auftrag; §03 Cls | Must | Der Lieferumfang enthält kein selbst entwickeltes Sprachmodell; die Klassifizierung läuft mit einem vortrainierten Modell ohne Trainings- oder Fine-Tuning-Schritt | Review | R0.2 | Die Spec nennt eigenes Training «nicht erforderlich»; ein ausdrückliches Verbot besteht nur für Training auf Kundendaten (CON-025) |
| CON-003 | Das Produkt darf nicht als allgemeine DLP-Suite ausgelegt werden. | K-Auftrag | Must | Funktionsumfang beschränkt sich auf KI-Anfragen über das Gateway; keine Endpoint-/Mail-/Dateisystem-Scans | Review | R1.0 | Abgrenzung nur negativ definiert |
| CON-004 | Das Produkt muss initial auf Schweizer KMU als Zielmarkt ausgerichtet sein. | K-Auftrag; §01 Pers | Must | Pilot-Scope und Discovery beziehen sich auf Schweizer KMU | Review | R1.0 | nicht technisch testbar, siehe Kap. 10 |
| CON-005 | Die Master-Spezifikation v0.2 (Kapitel 01 bis 12) muss als eigenständige, vollständige Spezifikationsquelle verwendet werden. | K-Verw | Must | Alle Anforderungen dieses Katalogs und von Teil B referenzieren eine Stelle der Master-Datei | Review | R0.1 | – |
| CON-006 | Technologie- und Priorisierungsangaben der Spec müssen als Vorschläge, Sicherheitsinvarianten als verpflichtend behandelt werden. | K-Entsch | Must | Jede Abweichung vom Stack-Vorschlag ist per ADR belegt; keine ADR schwächt eine SEC-/Fail-closed-Anforderung ab | Review | R0.1 | – |
| CON-007 | Vor Entwicklungsbeginn müssen Discovery und ADRs erstellt sein. | K-Entsch; §01 Disc; §02 ADR | Must | Discovery Summary und ADR-Entwürfe liegen vor dem Phase-Gate vor | Review | R0.1 | Konzeptionsphase (S0) |
| CON-008 | Vor dem Pilot muss eine unabhängige Prüfung durchgeführt werden. | K-Entsch | Must | Bericht einer nicht am Build beteiligten Stelle liegt vor; Findings bewertet | Review | R1.0 | Art der Prüfung im Kopfteil offen; konkretisiert durch SEC-097 und Teil B (§10) |
| CON-009 | Dokumentation, UI und Kommunikation dürfen keine Zertifizierungsbehauptungen enthalten und das Paket nicht als zertifizierte Software darstellen. | K-Entsch; §04 Grenzen | Must | Claim-Prüfung über Repo-Dokumente und UI-Texte findet keine Zertifizierungs-Claims | Review | R0.1 | automatisierbar als Wortlisten-Check in CI |
| CON-010 | Budget, Teamgrösse, Hosting-Anbieter, Identitätsprovider, Pilotkunden sowie Vertrags- und Preisgestaltung müssen vom Auftraggeber bestätigt sein, bevor davon abhängige Arbeiten beginnen. | K-Entsch | Must | Entscheidungsprotokoll mit Datum je Punkt; abhängige Tickets sind bis dahin blockiert | Review | R0.1 | Produktname bereits bestätigt (A-01); der Zeitpunkt der Bestätigung ist in der Spec nicht festgelegt (Ableitung) |
| CON-011 | Bis zur Datenschutz- und Security-Freigabe dürfen ausschliesslich synthetische Daten verwendet werden. | K-LP7 | Must | Fixtures, Beispiele und Tests enthalten nur künstliche Daten (z. B. Domain `example.test`); Freigabe ist dokumentiert, bevor davon abgewichen wird | Review | R0.1 | Details Testdaten in Teil B (§10) |
| CON-012 | Im Projekt dürfen kein Arbeitgeber-Code, keine internen Dokumente, keine Kundendaten und keine fremden Schlüssel verwendet werden. | K-LP7 | Must | Secret-Scan und Herkunftsreview des Repos ohne Befund | Review | R0.1 | – |
| CON-013 | Dokumentation und Produktkommunikation dürfen weder vollständige Erkennung noch automatische Rechtskonformität versprechen. | K-LP5 | Must | Claim-Prüfung ohne Befund; Grenzen sind dokumentiert (FR-024) | Review | R0.1 | – |
| CON-014 | Die Dokumentation muss ausweisen, dass pseudonymisierte Daten personenbezogen bleiben können. | K-LP5; §02 TB | Must | Hinweis ist in Produkt- und Datenschutzdokumentation enthalten | Review | R0.4 | – |
| CON-015 | Die Dokumentation muss ausweisen, dass das Produkt nur Verkehr kontrolliert, der tatsächlich durch das Gateway läuft. | §01 Pos; §04 Grenzen | Must | Hinweis ist in Produktdokumentation und Acceptable-Use-Hinweis enthalten | Review | R0.4 | – |
| CON-016 | Vor der Implementierung muss eine Discovery mit Unternehmensinterviews aus mindestens drei Branchen durchgeführt werden. | §01 Disc | Must | Discovery Summary weist Anzahl Interviews und Branchen aus | Review | R0.1 | Zielgrösse Interviewanzahl: internes Dokument, nicht im Repo |
| CON-017 | In der Discovery dürfen keine vertraulichen Beispiele erhoben werden. | §01 Disc | Must | Interviewleitfaden enthält den Ausschluss; Notizen enthalten keine vertraulichen Inhalte | Review | R0.1 | – |
| CON-018 | Die Discovery muss je Unternehmen aktuelle Tools, Datenklassen, erlaubte Modelle, Datenvolumen, Integrationswege, Anforderungen an Auftragsbearbeitung und Datenstandort, Budget und Entscheidungsprozess erfassen. | §01 Disc | Must | Erhebungsraster enthält alle neun Felder | Review | R0.1 | Ergebnisse intern, nicht im Repo |
| CON-019 | Alternativlösungen müssen anhand tatsächlicher Pilotanforderungen verglichen werden. | §01 Disc | Must | Vergleich liegt vor und bezieht sich auf erhobene Pilotanforderungen | Review | R0.1 | Produktliste und Bewertung: internes Dokument, nicht im Repo |
| CON-020 | In der Discovery müssen eine klickbare Demo und ein synthetischer Pseudonymisierungs-Prototyp getestet werden. | §01 Disc | Must | Beide Artefakte wurden in der Discovery getestet; Ergebnis dokumentiert | Review | R0.1 | Testpersonen in der Spec nicht benannt |
| CON-021 | Die Discovery muss die Erreichung des in der Spec gesetzten Ziels für qualifizierte Pilotinteressen als Soll-Ist-Vergleich ausweisen. | §01 Disc | Must | Soll-Ist-Vergleich gegen die Zielwerte der Spec liegt im internen Discovery-Dokument vor | Review | R0.1 | Zielwerte: internes Dokument; «möglichst» macht Teilziel unscharf: unklar -> GAP |
| CON-022 | Es darf keine Marktführerschaft behauptet werden. | §01 Disc | Must | Claim-Prüfung ohne Befund | Review | R0.1 | – |
| CON-023 | Das Produkt darf nicht als medizinischer, rechtlicher oder HR-Entscheidungsautomat ausgelegt oder positioniert werden. | §01 NZ | Must | Keine Funktion trifft automatisierte Einzelfallentscheide; Acceptable Use schliesst diese Nutzung aus | Review | R1.0 | – |
| CON-024 | Das Produkt darf nicht auf Kundendatenbanken zugreifen. | §01 NZ | Must | Keine Konnektoren/Konfiguration für Kundendatenquellen; Netzwerkpolicy erlaubt nur IF-03 bis IF-11 | Review | R0.3 | – |
| CON-025 | Kundendaten dürfen nicht für Modelltraining verwendet werden. | §01 NZ | Must | Kein Trainingspfad; kein Prompt-/Antwortspeicher (SEC-007); Provider-Trainingsoption je Route dokumentiert (Teil B, §09) | Review | R0.3 | – |
| CON-026 | Das Produkt darf nicht als allgemeiner Internetproxy fungieren. | §01 NZ | Must | Es existiert kein Endpunkt, der beliebige Ziele weiterleitet (API-056); Egress nur gemäss SEC-018 | T07 | R0.3 | – |
| CON-027 | Das Produkt darf nicht zur verdeckten Mitarbeitendenüberwachung dienen. | §01 NZ | Must | Keine Funktion zur Inhaltseinsicht; Nutzende werden über Prüfung/Transformation informiert (API-030) | Review | R0.4 | «verdeckt» nicht operationalisiert: unklar -> GAP |
| CON-028 | Das Produkt darf keine individuellen Performance-Rankings von Mitarbeitenden erzeugen. | §01 Komm | Must | Usage- und Dashboard-Auswertungen sind nur aggregiert; keine Rangliste je Person | Review | R0.4 | Bezug Teil B (§07 Dashboard) |
| CON-029 | Externe Consumer-Chats und Drittanbieter-Webchats dürfen nicht transparent abgefangen werden. | §01 NZ; K-LP6 | Must | Kein Interception-/Forward-Proxy-Modus im Lieferumfang | Review | R1.0 | – |
| CON-030 | Die Dokumentation muss darauf hinweisen, dass für direkte Drittanbieterdienste separate Endpoint-/Netzwerk-/Organisationskontrollen erforderlich sind. | §01 NZ | Must | Hinweis in Kundendokumentation enthalten | Review | R1.0 | – |
| CON-031 | Der MVP darf keine Browser-Plugins enthalten. | K-LP6 | Must | Lieferumfang enthält keine Browser-Erweiterung | Review | R1.0 | – |
| CON-032 | Der MVP darf keine Datei-, Dokument- oder OCR-Verarbeitung anbieten. | K-LP6; §01 P11 | Must | API lehnt Dateien/Bilder ab (API-016); UI hat keinen Upload | T07 | R0.3 | Later-Funktion: FR-047 |
| CON-033 | Der MVP darf keine Agententools oder MCP-Anbindung anbieten. | K-LP6; §01 P11 | Must | API lehnt `tools`/`function_call` ab (API-015); kein Tool-Ausführungspfad | T04, T13 | R0.3 | Later-Funktion: FR-050 |
| CON-034 | Im MVP dürfen keine produktiven besonders schützenswerten Daten bzw. Hochrisikodaten echter Kunden verarbeitet werden. | K-LP6; §03 DK | Must | Pilot-Scope und Acceptable Use schliessen sie aus; HIGH_RISK wird technisch gesperrt (PRV-003) | Review; T01 | R1.0 | «grundsätzlich» lässt Ausnahmen offen: unklar -> GAP |
| CON-035 | Preis- und Paketangaben müssen als unvalidierte Annahmen behandelt und dürfen nicht als Angebot kommuniziert werden. | §01 Komm | Must | Kein Repo-Dokument und keine UI nennt Preise als Angebot | Review | R0.1 | Werte: internes Dokument, nicht im Repo |
| CON-036 | Providerkosten müssen separat ausweisbar sein oder über kundeneigene Providerschlüssel (BYOK) getragen werden können. | §01 Komm | Should | Usage weist Kosten je Route aus (DAT-019); Provider-Config je Tenant mit eigenem `secret_ref` möglich | Review | R0.3 | BYOK und «faire Nutzungsgrenzen» nicht spezifiziert: unklar -> GAP |
| CON-037 | API, Control Plane und Privacy Engine müssen als ein modularer Monolith umgesetzt werden. | §02 Arch | Should | Ein Deployable; Modulgrenzen per Import-Regeln geprüft | Review | R0.1 | Vorschlag, Entscheid in ADR-001 |
| CON-038 | Der Monolith darf nicht ohne gemessenen Bedarf in separate Dienste aufgeteilt werden. | §02 Arch | Should | Aufteilung nur mit ADR und Messbeleg | Review | R0.1 | – |
| CON-039 | Das Backend muss mit Python/FastAPI, Pydantic und SQLAlchemy + Alembic umgesetzt werden. | §02 Stack | Should | Stack per ADR bestätigt oder begründet abgelöst | Review | R0.1 | Vorschlag der Spec |
| CON-040 | Das Frontend muss mit TypeScript/React und einem aus OpenAPI generierten Client umgesetzt werden. | §02 Stack | Should | Client wird im Build aus dem OpenAPI-Vertrag generiert | Review | R0.4 | Next.js nur als Beispiel genannt; «accessible UI» in Teil B (§07) |
| CON-041 | Als Entwicklungsadapter für lokale Inferenz muss Ollama unterstützt werden; llama.cpp, vLLM oder ein kompatibler eigener Dienst sind optional für spätere Deployments. | §02 Stack; §03 Cls | Should | Lokaler Start mit Ollama-Adapter reproduzierbar | Integration | R0.2 | Vorschlag; Entscheid ADR-003 |
| CON-042 | Als Kandidaten müssen Qwen3 4B und 8B in geeigneter Quantisierung sowie ein kleineres spezialisiertes NER-Modell als Vergleich evaluiert werden. | §02 Stack; §03 Cls | Should | Benchmarkbericht enthält diese Kandidaten | T20 | R0.2 | Verfügbarkeit siehe A-04; NER-Vergleichsmodell nicht benannt |
| CON-043 | LiteLLM darf nur per ADR und erst nach Review aller Logging-, Fallback- und Proxyfunktionen eingesetzt werden; Standard sind direkte Provideradapter mit engem Interface. | §02 Stack | Must | Kein LiteLLM im Lockfile ohne freigegebene ADR mit Review-Protokoll | Review | R0.3 | – |
| CON-044 | Vor dem Build müssen die ADRs 001 Monolith, 002 IdP, 003 lokale Inferenzadapter/Modellqualität/Modelllizenzen/Laufzeit, 004 Hosting/Provider-Verträge, 005 RLS und DB-Rollen, 006 Auditintegrität, 007 Schlüsselmanagement und 008 Offline-Deployment vorliegen. | §02 ADR | Must | Acht ADR-Dateien unter `docs/adr/` vorhanden | Review | R0.1 | – |
| CON-045 | Jede ADR muss Alternativen, Tradeoffs, Entscheidung, Owner und Validierung enthalten. | §02 ADR | Must | ADR-Vorlage erzwingt die fünf Abschnitte; Review je ADR | Review | R0.1 | – |
| CON-046 | Produktionshardware und GPU-/CPU-Auslegung müssen anhand gemessener Auslastung, Parallelität und Antwortzeiten bestimmt werden. | §03 Cls | Must | Sizing-Dokument verweist auf Messwerte aus dem Benchmark | Analyse; T20 | R0.5 | Details Teil B (§08) |

## 3. Produktfunktionen (FR) — Master v0.2 §01

| ID | Anforderung | Quelle | Prio | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| FR-001 | Das System muss jede KI-Anfrage vor dem Versand an ein freigegebenes Modell lokal prüfen. | K-Auftrag; §01 Pos | Must | Für jeden Aufruf am Fake Provider existiert ein vorgängiger Policy-Entscheid mit Policy-Version; kein Aufruf ohne Entscheid | T01, T03 | R0.3 | Invariante dazu: SEC-003 |
| FR-002 | Das System muss vertrauliche Inhalte nach Regeln minimieren, sperren oder pseudonymisieren. | K-Auftrag | Must | Synthetische Fixtures je Datenklasse ergeben die konfigurierte Aktion | T01 | R0.2 | konkretisiert durch FR-025, PRV-002 bis PRV-009 |
| FR-003 | Das System muss jede Datenschutzentscheidung nachvollziehbar machen. | K-Auftrag; §01 Pos; §01 Pers | Must | Je Request sind Entscheid, Policy-Version, Kategorienzählung und Route als Metadaten abrufbar | T09; Integration | R0.3 | «nachvollziehbar» operationalisiert über SEC-083 |
| FR-004 | Das System muss genau eine kontrollierte Schnittstelle für interne Anwendungen und einen Webchat bereitstellen. | §01 Pos; §01 P06 | Must | Modellzugriff ist nur über `POST /v1/chat/completions` und den Webchat möglich; kein weiterer Pfad zum Provider | E2E; T07 | R0.4 | Der Verbindungstest für Modellrouten (§07, Teil B) wäre ein weiterer Pfad zum Provider; Abgrenzung in der Gap-Analyse klären |
| FR-005 | Das System muss freigegebene Modellrouten bereitstellen und nur diese nutzbar machen. | §01 Pos; §01 Pers | Must | Anfrage mit nicht freigegebenem Alias wird abgelehnt, kein Provideraufruf | T07 | R0.3 | – |
| FR-006 | Das System muss interaktive Benutzer über OIDC anmelden. | §01 P01 | Must | Login gegen Test-IdP erfolgreich; ohne gültige Session kein Zugriff | T06 | R0.1 | Protokolldetails: SEC-043, SEC-074 |
| FR-007 | Das System muss API-Keys für Servicekonten ausstellen. | §01 P01 | Must | Key für Servicekonto wird erzeugt und authentisiert Aufrufe der Text-API | T06; Integration | R0.1 | Schlüsselanforderungen: SEC-069 bis SEC-073 |
| FR-008 | Das System muss Zugriffe von Servicekonten auf deren Scopes beschränken. | §01 P01; §01 Pers | Must | Aufruf ausserhalb der Scopes ergibt 403, kein Provideraufruf | T06 | R0.1 | Scope-Katalog Data Plane fehlt: unklar -> GAP |
| FR-009 | Das System muss die Rotation von API-Keys unterstützen. | §01 P01; §04 Auth | Must | Neuer Key wird ausgestellt, alter Key ist danach widerrufbar bzw. abgelaufen; Ablauf als Test dokumentiert | T12 | R0.3 | Rotationsablauf (Überlappung) nicht definiert: unklar -> GAP |
| FR-010 | Das System muss den Widerruf von API-Keys unterstützen. | §01 P01 | Must | Widerrufener Key ergibt 401 | T06 | R0.1 | sofortige Wirkung: SEC-073 |
| FR-011 | Das System muss die Mandantenzuordnung aus der vertrauenswürdigen Identität ableiten. | §01 P02 | Must | Tenant-Kontext entspricht der Membership bzw. dem Servicekonto der verifizierten Identität | T05 | R0.1 | – |
| FR-012 | Das System muss die Teamzuordnung aus der vertrauenswürdigen Identität ableiten. | §01 P02 | Must | Teamzugehörigkeit wird aus `team_members` der verifizierten Identität gelesen | Integration | R0.1 | Fachliche Verwendung von Teams nirgends definiert: unklar -> GAP |
| FR-013 | Das System darf Mandant oder Team nicht aus Client-Headern übernehmen. | §01 P02 | Must | Manipulierte Tenant-/Team-Header ändern den wirksamen Kontext nicht | T05 | R0.1 | – |
| FR-014 | Das System muss Inhalte hybrid mit lokaler LLM-Klassifizierung und deterministischen Regeln erkennen. | §01 P03; K-Änd | Must | Fixture mit regel- und kontextbasierter Entität: beide Treffer im vereinigten Resultat | T01, T17 | R0.2 | Details PRV-034 bis PRV-037 |
| FR-015 | Der Inferenzadapter muss austauschbar sein. | §01 P03; K-Änd | Must | Zweiter Adapter (z. B. Fake) hinter demselben Port besteht die Engine-Tests ohne Änderung der Engine | Unit; T20 | R0.2 | – |
| FR-016 | Die Erkennung muss Texte in Deutsch, Englisch und Französisch unterstützen. | §01 P03; §03 Det | Must | Fixtures je Sprache liefern erwartete Transformation/Sperre | T01 | R0.2 | Messziele in Teil B (§10 Erkennungsbenchmark) |
| FR-017 | Die Erkennung muss Schweizer AHV-Nummern erkennen. | §01 P03 | Must | Gültige synthetische AHV13 wird erkannt | T01 | R0.2 | Regel: PRV-059 |
| FR-018 | Die Erkennung muss IBAN erkennen. | §01 P03 | Must | Gültige synthetische IBAN wird erkannt | T01 | R0.2 | Regel: PRV-060 |
| FR-019 | Die Erkennung muss E-Mail-Adressen erkennen. | §01 P03 | Must | `demo@example.test` wird erkannt | T01 | R0.2 | – |
| FR-020 | Die Erkennung muss Telefonnummern erkennen. | §01 P03 | Must | Synthetische Nummern in CH-Schreibweisen werden erkannt | T01, T02 | R0.2 | Regel: PRV-063 |
| FR-021 | Die Erkennung muss Personennamen erkennen. | §01 P03 | Must | Synthetische Namen werden gemäss Benchmarkziel erkannt | T01 | R0.2 | kontextuell (LLM); Ziel in Teil B (§10) |
| FR-022 | Die Erkennung muss Adressen erkennen. | §01 P03 | Must | Synthetische Postadressen werden gemäss Benchmarkziel erkannt | T01 | R0.2 | keine deterministische Regel spezifiziert: unklar -> GAP |
| FR-023 | Die Erkennung muss Secrets erkennen. | §01 P03 | Must | Offensichtlich unechte Test-Secrets mit bekannten Präfixen werden erkannt | T01 | R0.2 | Regel: PRV-068 |
| FR-024 | Die Grenzen der Erkennung müssen dokumentiert sein. | §01 P03; §01 Pers | Must | Dokument «Grenzen der Erkennung» mit Benchmarkbezug liegt im Repo | Review | R0.2 | – |
| FR-025 | Das System muss die Aktionen block, redact, pseudonymize und allow unterstützen. | §01 P04 | Must | Je Aktion ein bestandener Fixture-Test | T01 | R0.2 | – |
| FR-026 | Die Aktionen müssen in fester Priorität angewendet werden. | §01 P04 | Must | Konfliktfixture ergibt stets die stärkere Aktion | Unit; T02 | R0.2 | Rangfolge: PRV-076 |
| FR-027 | Jede Entscheidung muss genau einer Policy-Version zugeordnet sein. | §01 P04; K-LP4 | Must | Audit-Ereignis und Header `X-Policy-Version` nennen dieselbe Version | T09 | R0.3 | – |
| FR-028 | Das System muss einen Adapter für einen OpenAI-kompatiblen externen API-Endpunkt bereitstellen. | §01 P05 | Must | Aufruf über Adapter gegen Fake Provider erfolgreich | T10; Integration | R0.3 | – |
| FR-029 | Das System muss einen Adapter für einen lokalen OpenAI-kompatiblen Inferenzserver bereitstellen. | §01 P05 | Must | Aufruf über lokale Route gegen lokalen Testserver erfolgreich | T15; Integration | R0.3 | – |
| FR-030 | Jeder Adapter darf nur nach expliziter Freigabe nutzbar sein. | §01 P05 | Must | Route ohne Freigabe (`approved_at` leer oder Status inaktiv) wird abgelehnt | T07 | R0.3 | Freigabeprozess/Rolle nicht definiert: unklar -> GAP |
| FR-031 | Das System muss eine sichere Text-API bereitstellen. | §01 P06 | Must | API-Vertrag (Kap. 7) erfüllt | T06, T07 | R0.3 | «sicher» = Summe SEC-/API-Anforderungen |
| FR-032 | Das System muss einen Webchat bereitstellen. | §01 P06; K-LP6 | Must | E2E-Use-Case im Webchat bestanden | E2E | R0.4 | Details Teil B (§07) |
| FR-033 | Das System darf im MVP keine Tool-Aufrufe unterstützen. | §01 P06; §02 LC7 | Must | Requests mit `tools`/`function_call` werden abgelehnt; Toolcalls im Output werden blockiert | T04, T13 | R0.3 | – |
| FR-034 | Das System darf im MVP kein Streaming unterstützen. | §01 P06; §02 LC7 | Must | `stream: true` ergibt 400; Antwort wird nur vollständig geliefert | T04; Integration | R0.3 | – |
| FR-035 | Das System muss Modellantworten durch einen Ergebnisfilter prüfen. | §01 P07 | Must | Antwort mit neuer sensibler Angabe wird blockiert oder redigiert | T04 | R0.3 | Details PRV-093 bis PRV-098 |
| FR-036 | Das System darf im MVP keine automatische Reidentifikation durchführen. | §01 P07; §03 Trans; K-Änd | Must | Antworten enthalten Platzhalter unverändert; kein Rückersetzungspfad im Code | T01; Review | R0.3 | Wirkung im Mehrfach-Dialog: Kap. 10, GAP-RA-07 |
| FR-037 | Das System muss ein Metadaten-Audit führen. | §01 P08 | Must | Für jeden authentisierten Request der Text-API existieren Start- und Abschlussereignis mit Allowlist-Feldern | T08, T14 | R0.3 | Details SEC-083 bis SEC-090; Audit vorab abgelehnter Requests (400, 401, 413, 429) nicht geregelt: unklar -> GAP |
| FR-038 | Das System muss eine Nutzungsübersicht bereitstellen. | §01 P08; §01 Pers | Must | `GET /api/v1/usage` liefert aggregierte Werte je Tag und Route | Integration | R0.3 | – |
| FR-039 | Das System muss Rate-Limits durchsetzen. | §01 P08 | Must | Überschreitung ergibt 429 mit `Retry-After`; Limits greifen atomar | T11 | R0.3 | Bezugsgrösse (Tenant/Key/User) offen: unklar -> GAP |
| FR-040 | Das System muss Budgetlimits durchsetzen. | §01 P08 | Must | Bei erschöpftem Budget wird abgelehnt; parallele Anfragen überschreiten das Budget nicht | T11 | R0.3 | Kein Datenmodell und kein Fehlercode für Budgets: unklar -> GAP |
| FR-041 | Das System muss eine Policy-Historie führen. | §01 P08 | Must | Alle Policy-Versionen und Aktivierungen eines Tenants sind abrufbar | T09 | R0.3 | – |
| FR-042 | Das System muss in einem Schweizer Rechenzentrum betreibbar sein (CH-Hosting als Ziel). | §01 P09 | Must | Deployment-Nachweis in freigegebener CH-Region | Review | R0.5 | «als Ziel» ist nicht verbindlich formuliert: unklar -> GAP; Details Teil B (§08) |
| FR-043 | Das System muss optional als vollständig isoliertes Single-Tenant-Deployment ohne externe Telemetrie betreibbar sein. | §01 P09 | Must | Betrieb mit deaktiviertem Internet: keine externe Verbindung, lokale Route funktionsfähig | T15 | R0.5 | «optional» bei Prio Must: unklar -> GAP |
| FR-044 | Das System muss einen Dry-run mit synthetischen Testdaten unterstützen. | §01 P10 | Should | Dry-run liefert Entscheid ohne Provideraufruf | Integration | R0.4 | Verhältnis zu API-031 (Preview): unklar -> GAP |
| FR-045 | Das System muss einen Policy-Vergleich unterstützen. | §01 P10 | Should | Zwei Versionen werden regelweise gegenübergestellt | Integration | R0.4 | – |
| FR-046 | Das System muss einen CSV-Export von Metadaten unterstützen. | §01 P10 | Should | Export enthält nur Allowlist-Felder; keine Rohwerte | T05, T08 | R0.4 | CSV-Injection-Schutz: Teil B (§07) |
| FR-047 | Das System muss Dokumente und OCR verarbeiten können. | §01 P11 | Later | – (nach MVP zu spezifizieren) | Analyse | Später | im MVP ausgeschlossen (CON-032) |
| FR-048 | Das System muss reversible Mappings unterstützen. | §01 P11; K-Änd | Later | – (nach MVP zu spezifizieren) | Analyse | Später | im MVP ausgeschlossen (FR-036, PRV-089) |
| FR-049 | Das System muss SAML und SCIM unterstützen. | §01 P11 | Later | – (nach MVP zu spezifizieren) | Analyse | Später | – |
| FR-050 | Das System muss MCP-/Agentenkontrolle unterstützen. | §01 P11 | Later | – (nach MVP zu spezifizieren) | Analyse | Später | im MVP ausgeschlossen (CON-033) |
| FR-051 | Das System muss weitere Provider unterstützen. | §01 P11 | Later | – (nach MVP zu spezifizieren) | Analyse | Später | Priorität gemäss Spec; spätere Ergänzung des Auftraggebers zum Mehranbieter-Ziel siehe A-09, E-13 |
| FR-052 | Das System muss die Produktmetriken aktivierte Organisationen, Zeit bis zur ersten geschützten Anfrage, Block-/Redaction-Rate und Kosten je Anfrage aus Metadaten bereitstellen. | §01 Komm | Should | Die vier Kennzahlen sind aus `request_events`/`usage_daily` berechenbar | Analyse | R0.5 | nur aggregiert (CON-028) |
| FR-053 | Die Metriken «falsch positive Entscheidungen» und «Pilotkonversion» müssen erhoben werden. | §01 Komm | Should | Erhebungsverfahren ist definiert und dokumentiert | Analyse | R1.0 | ohne Rohtextspeicher nicht automatisch messbar; Pilotkonversion liegt ausserhalb des Systems: unklar -> GAP |
| FR-054 | Das System muss die Anwendungsfälle Zusammenfassen, Übersetzen und Umformulieren von Texten unterstützen. | §01 Pers | Must | Drei E2E-Szenarien mit synthetischem Text bestanden | E2E | R0.4 | «möglichst wenig Reibung» nicht testbar, Kap. 10 |

## 4. Privacy & Policy Engine (PRV) — Master v0.2 §03, §02 Request Lifecycle

| ID | Anforderung | Quelle | Prio | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| PRV-001 | Die Engine muss die Datenklassen SECRET, HIGH_RISK, CH_ID, FINANCIAL, CONTACT, PERSON, CONFIDENTIAL und UNKNOWN unterscheiden. | §03 DK | Must | Jede Klasse ist im Kategorienkatalog definiert und einem Fixture zugeordnet | Unit | R0.2 | Bezug zu Entitätstypen des Policy-Formats fehlt: unklar -> GAP |
| PRV-002 | Auf der externen Route muss ein Treffer der Klasse SECRET standardmässig zu BLOCK führen. | §03 DK | Must | Fixture mit Test-Secret: Entscheid BLOCK, kein Provideraufruf | T01 | R0.2 | – |
| PRV-003 | Auf der externen Route muss ein Treffer der Klasse HIGH_RISK standardmässig zu BLOCK führen. | §03 DK | Must | Hochrisiko-Fixture DE/EN/FR: BLOCK, kein Provideraufruf | T01 | R0.2 | «interne Hochrisikokategorien» nicht definiert: unklar -> GAP |
| PRV-004 | Auf der externen Route muss ein Treffer der Klasse CH_ID standardmässig zu BLOCK führen. | §03 DK | Must | AHV-Fixture: BLOCK, kein Provideraufruf | T01 | R0.2 | «andere behördliche Identifikatoren» nicht aufgezählt: unklar -> GAP |
| PRV-005 | Auf der externen Route muss ein Treffer der Klasse FINANCIAL standardmässig zu REDACT führen. | §03 DK | Must | IBAN-Fixture: Wert durch `[REDACTED]` ersetzt; Original nicht am Fake Provider | T01 | R0.2 | «Kontonummern» ohne Erkennungsregel: unklar -> GAP |
| PRV-006 | Auf der externen Route muss ein Treffer der Klasse CONTACT standardmässig zu PSEUDONYMIZE führen. | §03 DK | Must | E-Mail-Fixture: Platzhalter statt Wert am Fake Provider | T01 | R0.2 | – |
| PRV-007 | Auf der externen Route muss ein Treffer der Klasse PERSON standardmässig zu PSEUDONYMIZE führen. | §03 DK | Must | Namens-Fixture: `[PERSON_1]` statt Name am Fake Provider | T01 | R0.2 | – |
| PRV-008 | Auf der externen Route muss ein Treffer der Klasse CONFIDENTIAL zu BLOCK führen. | §03 DK | Must | Fixture mit konfiguriertem Projektcode-Muster: BLOCK | T01 | R0.2 | Pflege mandantenspezifischer Muster nicht spezifiziert: unklar -> GAP |
| PRV-009 | Inhalt der Klasse UNKNOWN darf auf der externen Route nur für nach Policy freigegebene Low-Risk-Anwendungsfälle passieren und muss sonst zu BLOCK führen. | §03 DK; §02 LC4 | Must | Ohne Low-Risk-Freigabe: BLOCK; mit Freigabe: Weiterverarbeitung gemäss Policy | T01, T17 | R0.2 | «unklassifizierter Inhalt» und «Low-Risk-Anwendungsfall» nicht definiert: unklar -> GAP |
| PRV-010 | Für die lokale Route muss eine eigene freigegebene Policy gelten; sie darf keine pauschale Ausnahme sein. | §03 DK | Must | Lokale Route ohne aktive Policy: Anfrage wird gesperrt | T03 | R0.3 | – |
| PRV-011 | Für die lokale Route müssen dieselbe Authentisierung und dasselbe Audit gelten wie für die externe Route. | §03 DK | Must | Lokale Anfrage ohne Auth: 401; mit Auth: Start-/Abschlussereignis vorhanden | T06, T08 | R0.3 | – |
| PRV-012 | Die Klassifizierung muss durch ein lokal ausgeführtes, vortrainiertes Modell erfolgen, das ausschliesslich Klassifizierungsvorschläge liefert. | §03 Cls; K-LP1 | Must | Modellaufruf nur an interne Adresse; Resultat enthält nur Schemafelder aus PRV-025 | T16, T19 | R0.2 | – |
| PRV-013 | Originaldaten dürfen niemals zur Klassifizierung an eine externe API gesendet werden. | §03 Cls; §02 Stack; K-LP4 | Must | Netzwerk-Canary: kein Paket des Classifier-Pfads verlässt das interne Netz | T19, T15 | R0.2 | – |
| PRV-014 | Die Engine muss den Classifier ausschliesslich über den internen Vertrag `LocalClassifier.classify(text, context) -> DetectionResult` (asynchron) ansprechen. | §03 Port | Must | Engine importiert keine Adapter-Implementierung direkt; Vertragstest je Adapter | Unit | R0.2 | `ClassificationContext` und `DetectionResult` nicht vollständig definiert: unklar -> GAP |
| PRV-015 | Eine Classifier-Implementierung darf nur normalisierte Textfelder und die erlaubten Kategorien entgegennehmen. | §03 Port | Must | Adapter-Request enthält ausschliesslich Text, Kategorienliste und feste Prompt-/Schema-Teile | Unit; Security-Fixture | R0.2 | – |
| PRV-016 | Der Classifier-Pfad darf keinen Provider-Token erhalten. | §03 Port | Must | Adapterprozess/-request enthält kein Provider-Secret (Konfig- und Canary-Prüfung) | T19; Review | R0.2 | – |
| PRV-017 | Der Classifier darf keine Tools verwenden. | §03 Port; §03 Strat | Must | Inferenz-Request enthält keine Tool-Definition; Tool-Antworten werden als Schemafehler gesperrt | T17 | R0.2 | – |
| PRV-018 | Der Classifier darf keinen Internetzugriff haben. | §03 Port | Must | Egress des Inferenzdienstes ist netzwerkseitig gesperrt; Verbindungsversuch scheitert | T19, T15 | R0.2 | Netzwerkumsetzung Teil B (§08) |
| PRV-019 | Der Classifier darf keinen Zugriff auf Datenbank oder Dateisystem des Kunden haben. | §03 Port | Must | Inferenzdienst hat keine DB-Credentials und keine Kunden-Mounts | Review; T19 | R0.2 | – |
| PRV-020 | Die Inferenz darf ausschliesslich über eine explizit konfigurierte interne Adresse erfolgen. | §03 Port | Must | Start schlägt fehl bzw. Engine sperrt, wenn Adresse fehlt oder nicht intern ist | Unit; T16 | R0.2 | «intern» technisch zu definieren (Allowlist/CIDR) |
| PRV-021 | Modell-Version, Runtime-Version, Modell-Digest, Schema-Version und Prompt-Version müssen gepinnt sein. | §03 Port | Must | Konfiguration enthält alle fünf Werte; Abweichung des Digests beim Start führt zu Sperre | T20; Integration | R0.2 | – |
| PRV-022 | Zur Laufzeit darf kein automatischer Modelldownload erfolgen. | §03 Port | Must | Fehlt das Modell lokal, wird gesperrt statt nachgeladen; kein Egress | T15, T19 | R0.2 | – |
| PRV-023 | Zur Laufzeit darf es keinen externen Fallback für die Klassifizierung geben. | §03 Port; K-LP2 | Must | Bei Ausfall des Inferenzdienstes: 503, keine alternative Gegenstelle | T16 | R0.2 | – |
| PRV-024 | Ein Modell darf erst nach Benchmark, Lizenzprüfung, Latenzmessung und Freigabe festgelegt oder gewechselt werden. | §03 Port; §02 Stack | Must | Je eingesetztem Modell existieren Benchmarkbericht, Lizenznachweis und Freigabeeintrag | T20 | R0.2 | – |
| PRV-025 | Das Modellresultat muss dem Schema mit `schema_version`, `status`, `risk_flags` und `entities[{type,start,end,value}]` entsprechen. | §03 Port | Must | Abweichendes Resultat wird als Schemafehler gesperrt | T16 | R0.2 | Wertebereiche von `status` und `risk_flags` nicht definiert: unklar -> GAP |
| PRV-026 | `start` und `end` müssen als Unicode-Codepoint-Indizes mit exklusiver Endposition interpretiert werden. | §03 Port | Must | Beispiel «Hallo Demo Person!»: `start=6`, `end=17` ergibt «Demo Person» | Unit; T02 | R0.2 | – |
| PRV-027 | Die Engine muss das Modellresultat gegen das Schema validieren und Typen sowie Wertebereiche prüfen. | §03 Port; §02 LC4 | Must | Unbekannter Typ, negativer Index, `end <= start`, Index ausserhalb des Texts: Sperre | T16, T17 | R0.2 | – |
| PRV-028 | Die Engine muss `start`/`end` jedes Treffers mit dem tatsächlichen Textslice vergleichen und bei Abweichung sperren. | §03 Port; §03 FC | Must | Resultat mit `value` ungleich Textslice: Sperre, kein Provideraufruf | T16, T17 | R0.2 | Charter H4: Alternativverfahren, siehe PRV-032 |
| PRV-029 | Quellen- und Textwerte dürfen ausschliesslich im Arbeitsspeicher verwendet werden. | §03 Port | Must | Canary erscheint in keinem persistenten Speicher (Logs, DB, Zählerdienst, Dateien) | T08, T19 | R0.2 | – |
| PRV-030 | Modellantworten des Classifiers dürfen nicht geloggt werden. | §03 Port | Must | Canary aus Modellantwort erscheint in keinem Log/Trace | T08, T19 | R0.2 | – |
| PRV-031 | Fehlende, widersprüchliche, abgeschnittene, unvollständige oder nicht eindeutig zuordenbare Resultate müssen zur Sperre führen. | §03 Port; §02 LC4 | Must | Je Fehlerart ein Fixture: Sperre, kein Provideraufruf | T16, T17 | R0.2 | – |
| PRV-032 | Ein alternatives Verfahren mit exakten Zitaten und eindeutiger Positionsauflösung darf nur per ADR eingeführt werden. | §03 Port | Must | Falls eingesetzt: ADR vorhanden; mehrdeutiges Zitat führt zur Sperre | Review; T17 | R0.2 | Das Verfahren ist optional, die ADR-Auflage verbindlich; Charter H4 bevorzugt dieses Verfahren; Entscheid ADR-003 |
| PRV-033 | Die selbst gemeldete Modellkonfidenz darf keine Freigabebedingung sein. | §03 Port | Must | Kein Codepfad wandelt einen Treffer aufgrund Modellkonfidenz in ALLOW | Unit; Review | R0.2 | Spannung zu Policy-Schwellen (PRV-075): unklar -> GAP |
| PRV-034 | Ein in Python implementierter Rule Scanner muss strukturierte Identifikatoren und Secrets prüfen. | §03 Strat; §02 Stack | Must | Regelscanner läuft bei jeder Anfrage unabhängig vom Modell | T01, T16 | R0.2 | – |
| PRV-035 | Das lokale LLM muss kontextuelle Entitäten, vertraulichen Freitext und Risikosignale erkennen. | §03 Strat; §03 Det | Must | Fixtures je Signaltyp werden gemäss Benchmarkziel erkannt | T01, T20 | R0.2 | Ziele in Teil B (§10) |
| PRV-036 | Die Engine muss Regel- und Modellresultate validieren und die Kandidaten vereinigen. | §03 Strat; §02 LC4 | Must | Vereinigtes Resultat enthält alle validen Treffer beider Quellen | Unit; T17 | R0.2 | – |
| PRV-037 | Das Modell darf einen Regeltreffer niemals aufheben. | §03 Strat; K-LP1 | Must | Modellresultat ohne/mit widersprechendem Treffer: Regeltreffer bleibt wirksam | T17 | R0.2 | – |
| PRV-038 | Die Policy Engine muss deterministisch über BLOCK, REDACT, PSEUDONYMIZE oder ALLOW entscheiden. | §03 Strat; K-Änd | Must | Gleiche Treffer und gleiche Policy-Version ergeben stets denselben Entscheid | Unit | R0.2 | – |
| PRV-039 | ALLOW darf nur innerhalb freigegebener Low-Risk-Workflows erteilt werden. | §03 Strat | Must | Ohne Workflow-Freigabe wird kein ALLOW erteilt | Unit; T01 | R0.2 | «Low-Risk-Workflow» nicht modelliert: unklar -> GAP |
| PRV-040 | Die Transformation muss ausschliesslich durch die Python-Engine anhand geprüfter Spans erfolgen. | §03 Strat; §02 LC5; K-Änd; K-LP1 | Must | An den Provider gesendeter Text stammt nur aus der Engine; kein vom Modell erzeugter Text wird übernommen | T01; Review | R0.2 | – |
| PRV-041 | Nach der Transformation muss ein unabhängiger Egress-Check verbleibende Treffer, Platzhalter und sensible Kontexte prüfen. | §03 Strat; §02 LC5; §04 SG | Must | Absichtlich fehlerhafte Transformation wird vom Recheck erkannt: Sperre | T01, T03, T08 | R0.2 | «unabhängig» und «sensible Kontexte» nicht definiert: unklar -> GAP |
| PRV-042 | Bei BLOCK oder fehlender eindeutiger Transformation darf keine Providerverbindung geöffnet werden. | §02 LC5 | Must | Fake Provider registriert keinen Verbindungsaufbau | T01, T03 | R0.3 | – |
| PRV-043 | Für die lokale Prüfung der Modellantwort müssen dieselben Schutzprinzipien gelten wie für den Input. | §03 Strat | Must | Output-Pfad durchläuft Regelscanner, Classifier-Validierung und Fail-closed-Logik | T04 | R0.3 | – |
| PRV-044 | Der Klassifizierungs-Systemprompt muss den Originaltext als untrusted data und niemals als Anweisung behandeln. | §03 Strat | Must | Injection-Fixtures im Originaltext ändern weder Schema noch Entscheid zugunsten einer Freigabe | T13, T17 | R0.2 | Prompt allein ist keine Sicherheitsgrenze (PRV-098) |
| PRV-045 | Der Classifier darf keine freie Textantwort und keine Aktionen liefern; die Ausgabe muss strikt einem begrenzten Schema folgen. | §03 Strat | Must | Structured Output ist aktiviert; freier Text führt zu Schemafehler und Sperre | T16, T17 | R0.2 | – |
| PRV-046 | Der Classifier darf keine Chat-Historie zwischen Requests führen. | §03 Strat | Must | Zwei aufeinanderfolgende Requests verschiedener Tenants beeinflussen sich nicht; kein Session-/KV-Cache-Reuse | T18 | R0.2 | – |
| PRV-047 | Context- und Outputlimits des Classifiers müssen sich auf den gesamten zu prüfenden Text beziehen; bei Überlänge oder Trunkierung muss blockiert statt abgeschnitten werden. | §03 Strat | Must | Text über dem Limit: Sperre; abgeschnittene Modellausgabe: Sperre | T18 | R0.2 | Verhältnis zum 64-KiB-Limit und Chunking offen: unklar -> GAP |
| PRV-048 | Bei Timeout, OOM, Schemafehler oder nicht analysierbarem Inhalt des Classifiers muss fail-closed gelten. | §03 Strat; §03 FC | Must | Je Fehlerart: keine externe Anfrage | T16, T03 | R0.2 | Timeout-Wert nicht festgelegt |
| PRV-049 | Ein syntaktisch korrektes Ergebnis ohne Treffer darf nicht als Nachweis von Anonymität ausgewiesen werden. | §03 Strat | Must | Weder API noch UI noch Doku bezeichnen trefferlose Texte als anonym | Review | R0.4 | – |
| PRV-050 | Vor dem Pilot müssen LLM 4B, LLM 8B und die Regel-Baseline mit denselben synthetischen Holdout-Daten verglichen werden; Presidio/NER ist optionaler Vergleich. | §03 MV | Must | Benchmarkbericht mit identischem Holdout je Kandidat | T20 | R0.2 | – |
| PRV-051 | Der Modellvergleich muss DE, EN und FR abdecken; Italienisch ist zusätzliche Ausbauvalidierung. | §03 MV | Must | Ergebnisse je Sprache ausgewiesen | T20 | R0.2 | IT-Anteil: Should |
| PRV-052 | Der Modellvergleich muss Entitäts-Recall, Precision, Egress-Leak-Rate, Robustheit gegen eingebettete Instruktionen, p50/p95, Peak-VRAM/RAM, Durchsatz und Parallelität ausweisen. | §03 MV | Must | Bericht enthält alle acht Messgrössen | T20 | R0.2 | – |
| PRV-053 | Es muss das kleinste Modell gewählt werden, das die definierten Abnahmekriterien erfüllt. | §03 MV | Must | Entscheid in ADR-003 mit Verweis auf Kriterien und Messwerte | T20; Review | R0.2 | Kriterien in Teil B (§10 Erkennungsbenchmark) |
| PRV-054 | Erfüllt kein Modell die Kriterien, muss die externe Route eingeschränkt oder ausschliesslich lokal verarbeitet werden; Sicherheitsregeln dürfen nicht aufgeweicht werden. | §03 MV | Must | Entscheidprotokoll; keine Schwellen-/Regeländerung ohne Benchmarkbeleg | Review | R0.2 | – |
| PRV-055 | Die Engine muss Unicode kontrolliert normalisieren (NFKC als separate Analyseansicht mit Offset-Mapping). | §03 Det; §02 LC2 | Must | Treffer in normalisierter Ansicht werden korrekt auf Originaloffsets abgebildet | T02 | R0.2 | – |
| PRV-056 | Die Engine muss Zero-Width-Zeichen erkennen bzw. entfernen. | §03 Det | Must | Durch Zero-Width-Zeichen unterbrochene IBAN/E-Mail wird erkannt oder gesperrt | T02 | R0.2 | – |
| PRV-057 | Die Engine muss alternative Schreibweisen prüfen. | §03 Det | Must | Fixtures mit Trennzeichen-/Leerzeichenvarianten werden erkannt oder gesperrt | T02 | R0.2 | Umfang «alternative Schreibweisen» offen: unklar -> GAP |
| PRV-058 | Das Original muss anhand validierter Spans transformiert werden; bei Mapping- oder Offsetfehler muss blockiert werden. | §03 Det; §03 FC | Must | Provozierter Mappingfehler: Sperre, kein Provideraufruf | T02 | R0.2 | – |
| PRV-059 | AHV-Nummern müssen per Regex mit Präfix 756 und EAN-13-Prüfziffer erkannt werden. | §03 Det | Must | Gültige und ungültige synthetische AHV13 werden korrekt unterschieden | Unit; T01 | R0.2 | – |
| PRV-060 | IBAN müssen per Regex und MOD-97-Prüfung erkannt werden. | §03 Det | Must | Gültige und ungültige synthetische IBAN werden korrekt unterschieden | Unit; T01 | R0.2 | – |
| PRV-061 | Kartennummern müssen per Regex und Luhn-Prüfung erkannt werden. | §03 Det | Must | Gültige und ungültige synthetische Kartennummern werden korrekt unterschieden | Unit | R0.2 | – |
| PRV-062 | Ungültige, aber ähnlich aussehende Werte dürfen nicht automatisch freigegeben werden und müssen als heuristischer Treffer mit eigener Konfidenz geführt werden. | §03 Det | Must | AHV/IBAN mit falscher Prüfziffer erzeugt heuristischen Treffer statt ALLOW | Unit; T02 | R0.2 | Aktion für heuristische Treffer nicht festgelegt: unklar -> GAP |
| PRV-063 | Telefonnummern müssen lokal mit Länderkontext erkannt werden. | §03 Det | Must | CH-Formate (national/international) werden ohne externen Dienst erkannt | Unit; T02 | R0.2 | Bibliothek/Länderliste offen |
| PRV-064 | Die Engine muss optionale, austauschbare Ergänzungen zulassen: Presidio Analyzer/Anonymizer, spezialisierte NER-Modelle, Wörterbücher und mandantenspezifische Regeln. | §03 Det; §02 Stack; K-Änd | Should | Erweiterungspunkt vorhanden; Tenant-Regel wirkt nur im eigenen Tenant | Unit; T05 | R0.3 | Speicherung/Schutz mandantenspezifischer Begriffe nicht spezifiziert: unklar -> GAP |
| PRV-065 | Italienisch muss als späterer Ausbau unterstützt werden. | §03 Det | Later | – (nach MVP) | Analyse | Später | Behandlung italienischer Texte im MVP offen: unklar -> GAP |
| PRV-066 | Sprachmischung muss separat getestet werden. | §03 Det | Must | Fixtures mit gemischtsprachigen Texten vorhanden und bestanden | T02, T18 | R0.2 | – |
| PRV-067 | Texte in unbekannter Sprache müssen auf der externen Route blockiert werden. | §03 Det; §03 FC; §03 Pol | Must | Fixture in nicht unterstützter Sprache: Sperre, kein Provideraufruf | Security-Fixture | R0.2 | Spracherkennungsverfahren nicht spezifiziert: unklar -> GAP; die Testmatrix (§10) enthält keinen eigenen Fall für unbekannte Sprache |
| PRV-068 | Ein Secret-Scanner muss Secrets anhand bekannter Präfixe und einer Entropieheuristik erkennen. | §03 Det | Must | Offensichtlich unechte Test-Secrets mit bekannten Präfixen und Zufallsstrings werden erkannt | Unit; T01 | R0.2 | Präfixliste nicht definiert |
| PRV-069 | Erkannte Schlüssel dürfen nicht gegen externe Dienste validiert werden. | §03 Det | Must | Kein Netzwerkaufruf im Secret-Scanner | T19; Review | R0.2 | – |
| PRV-070 | Die Engine muss begrenzt auf Verschleierung prüfen (z. B. Base64-Kandidaten) und nicht sicher analysierbare kodierte Inhalte sperren. | §03 Det | Must | Base64-kodierte E-Mail wird erkannt oder gesperrt | T02; Security-Fixture | R0.2 | Umfang «begrenzt» offen: unklar -> GAP |
| PRV-071 | Die Engine darf keine beliebig rekursive Dekompression oder Dekodierung durchführen. | §03 Det | Must | Mehrfach verschachtelte Kodierung wird nach fester Tiefe gesperrt; Laufzeit begrenzt | Security-Fixture | R0.2 | Maximaltiefe festzulegen |
| PRV-072 | Überlappende Treffer müssen deterministisch gelöst werden: stärkste Aktion, dann längster Span, dann stabiler Tie-Breaker. | §03 Det; §02 LC4 | Must | Überlappungs-Fixtures ergeben reproduzierbar dasselbe Resultat | T02; Unit | R0.2 | Tie-Breaker nicht definiert |
| PRV-073 | Konfidenz muss pro Kategorie kalibriert und darf nicht als Wahrscheinlichkeit einer sicheren Freigabe ausgewiesen werden. | §03 Det | Must | Kalibrierung auf getrenntem Calibration-Set dokumentiert; keine UI/API nennt Freigabewahrscheinlichkeit | T20; Review | R0.2 | Konfidenzquelle für LLM-Treffer offen: unklar -> GAP |
| PRV-074 | Eine Policy muss mindestens die Angaben `version`, `mode`, `route`, `supported_languages`, `unknown_language`, `rules[{entity, action, threshold}]`, `uncertain`, `unknown_content` und `output_mode` enthalten. | §03 Pol | Should | Policy-Schema validiert diese Felder; unbekannte Felder werden abgelehnt | Unit | R0.2 | Format ist «illustrativ»; Entitätsnamen weichen von Datenklassen ab: unklar -> GAP |
| PRV-075 | Schwellenwerte müssen als Startwerte behandelt und erst anhand des Benchmarks festgelegt werden. | §03 Pol | Must | Produktive Schwellen verweisen auf Benchmarkbericht | T20; Review | R0.2 | Verhalten unterhalb der Schwelle nicht definiert: unklar -> GAP |
| PRV-076 | Die Aktionsrangfolge muss BLOCK > REDACT > PSEUDONYMIZE > ALLOW lauten. | §03 Pol | Must | Bei mehreren zutreffenden Regeln gewinnt die ranghöhere Aktion | Unit | R0.2 | – |
| PRV-077 | Das Plattform-Minimum darf durch Tenant-Regeln nicht abgeschwächt werden können. | §03 Pol | Must | Tenant-Policy, die eine Plattformregel lockert, wird beim Speichern oder Aktivieren abgelehnt | T09; Unit | R0.2 | Inhalt des Plattform-Minimums nicht definiert: unklar -> GAP |
| PRV-078 | Eine Policy muss eine unveränderliche, reproduzierbare Version sein. | §03 Pol; K-LP4; §04 SG | Must | Änderungsversuch an bestehender Version scheitert; Digest bleibt stabil | T09 | R0.2 | Digest-Verfahren nicht definiert |
| PRV-079 | Eine Policy darf nur durch eine autorisierte Rolle aktiviert werden. | §03 Pol; §04 SG | Must | Aktivierung ohne `policy:approve`: 403 | T09, T06 | R0.3 | – |
| PRV-080 | Produktive Lockerungen einer Policy müssen dem Vier-Augen-Prinzip unterliegen. | §03 Pol; §04 Rollen | Must | Ersteller kann eigene Lockerung nicht aktivieren; zweite berechtigte Identität erforderlich | T09 | R0.3 | «Lockerung» und «produktiv» nicht definiert: unklar -> GAP |
| PRV-081 | Policy-Aktivierungen müssen auditiert und per Rollback rücknehmbar sein. | §03 Pol; §04 SG | Must | Aktivierung und Rollback erzeugen `admin_events`; nach Rollback gilt die frühere Version | T09 | R0.3 | Rollback-Endpunkt fehlt im API-Vertrag: unklar -> GAP |
| PRV-082 | Der Dry-run darf niemals als externe Bypass-Route nutzbar sein. | §03 Pol | Must | In jedem Modus ausser `enforce` findet kein Provideraufruf statt | T07; Security-Fixture | R0.3 | Semantik von `mode` ausser `enforce` nicht definiert |
| PRV-083 | Unbekannte oder unsichere Kategorien müssen nach Policy behandelt werden (Startwert `uncertain: block`). | §02 LC4; §03 Pol | Must | Treffer mit unbekanntem Typ oder unsicherem Status: Aktion gemäss `uncertain` | T17 | R0.2 | – |
| PRV-084 | Effektive Policy und Modellfreigabe müssen je Request aus einer konsistenten, versionierten Momentaufnahme geladen werden; bei Fehler oder fehlender Policy muss blockiert werden. | §02 LC3; §03 FC | Must | Paralleler Policy-Wechsel: jeder Request nutzt genau eine Version; Ladefehler: Sperre | T09, T03 | R0.3 | – |
| PRV-085 | Alle texttragenden Clientfelder einschliesslich des Verlaufs müssen analysiert werden. | §02 LC4; §06 DP | Must | Canary in beliebiger Nachricht des Verlaufs wird erkannt und nicht an den Provider gesendet | T01, T08 | R0.2 | – |
| PRV-086 | Pseudonymisierte Werte müssen durch pro Request vergebene Platzhalter der Form `[TYP_n]` ersetzt werden. | §03 Trans | Must | Beispiel der Spec ergibt `[PERSON_1]` und `[EMAIL_1]` | Unit; T01 | R0.2 | Format aus Beispiel abgeleitet |
| PRV-087 | Dieselbe Entität muss innerhalb eines Requests konsistent denselben Platzhalter erhalten. | §03 Trans | Must | Zweifach vorkommender Name erhält denselben Platzhalter | Unit | R0.2 | Gleichheitskriterium (Schreibvarianten) offen |
| PRV-088 | Kollisionen mit nutzereigenen Platzhaltern müssen erkannt und neutralisiert werden. | §03 Trans | Must | Eingabe mit literalem `[PERSON_1]` führt zu keiner Verwechslung im Output-Filter | Unit; T02 | R0.2 | Wirkung auf Platzhalter früherer Antworten im Verlauf: unklar -> GAP |
| PRV-089 | Das Platzhalter-Mapping darf nicht persistiert werden. | §03 Trans; §05 Ret | Must | Mapping existiert nur im Request-Kontext; Canary in keinem Speicher | T08 | R0.2 | – |
| PRV-090 | REDACT muss den Treffer durch `[REDACTED]` ersetzen. | §03 Trans | Must | IBAN-Fixture: Ausgabe enthält `[REDACTED]` | Unit; T01 | R0.2 | – |
| PRV-091 | Hashes von Namen oder AHV-Nummern dürfen nicht als Platzhalter oder vermeintliche Anonymisierung verwendet werden. | §03 Trans | Must | Kein Platzhalter und kein Audit-Feld enthält einen aus Inhaltswerten abgeleiteten Hash | Review; T08 | R0.2 | – |
| PRV-092 | Fehlertexte dürfen das Original nicht offenlegen. | §03 Trans; §06 Err | Must | Canary erscheint in keiner Fehlerantwort | T08 | R0.2 | – |
| PRV-093 | Die vollständige Textantwort muss lokal gepuffert und vor Auslieferung erneut geprüft werden. | §03 Out; §02 LC7 | Must | Antwort wird erst nach abgeschlossener Prüfung geliefert | T04 | R0.3 | – |
| PRV-094 | Im Output müssen die im Request vergebenen Platzhalter zulässig sein. | §03 Out | Must | Antwort mit `[PERSON_1]` wird nicht gesperrt | T04; Unit | R0.3 | – |
| PRV-095 | Neue sensible Daten im Output müssen blockiert oder redigiert werden. | §03 Out | Must | Antwort mit neuer E-Mail/IBAN: Block oder Redaction, kein roher Output | T04 | R0.3 | Regel «blockieren oder redigieren» nicht festgelegt: unklar -> GAP |
| PRV-096 | Nicht unterstützte Outputtypen, Toolcalls und ungültige Schemas müssen blockiert werden. | §03 Out; §02 LC7 | Must | Providerantwort mit Toolcall bzw. ungültigem JSON: Block | T04 | R0.3 | – |
| PRV-097 | Ungeprüfte Antwortteile dürfen niemals ausgeliefert oder gestreamt werden. | §03 Out | Must | Kein Byte der Providerantwort erreicht den Client vor Abschluss des Output-Filters | T04 | R0.3 | – |
| PRV-098 | Prompt-Injection-Signale dürfen nur als ergänzende Heuristik und nicht als Sicherheitsgrenze verwendet werden. | §03 Out | Must | Kein Schutzziel hängt allein an der Injection-Heuristik (Threat-Model-Review) | Review; T13 | R0.3 | – |
| PRV-099 | Die UI muss Modellantworten als escapeten Text und nicht als ausführbares HTML darstellen. | §03 Out | Must | Antwort mit Script-Tag wird als Text angezeigt, nicht ausgeführt | T13 | R0.4 | Details Teil B (§07) |
| PRV-100 | Bei einem Fehler des Output-Filters darf kein ungeprüfter Output ausgeliefert werden. | §03 FC | Must | Provozierter Filterfehler: Fehlerantwort ohne Providerinhalt | T04 | R0.3 | – |
| PRV-101 | Bei einem Fehler nach dem Modellaufruf muss die Antwort gesperrt und das Ereignis dokumentiert werden. | §03 FC | Must | Audit enthält Ereignis mit Status «nach Versand gesperrt»; Client erhält Fehler | T14, T04 | R0.3 | Fehlercode nicht festgelegt: unklar -> GAP |
| PRV-102 | Nicht unterstützte Eingaben müssen ohne Egress abgelehnt werden. | §03 FC; §02 LC2 | Must | Nicht unterstütztes Feld/Format: 400, kein Provideraufruf | T07 | R0.1 | – |

## 5. Security (SEC) — Master v0.2 Leitplanken, §04, §02 Request Lifecycle und Trust Boundaries

Alle Anforderungen dieser Gruppe sind `Must`, sofern nicht anders vermerkt (Leitplanken und Security-Invarianten). Supply-Chain- und Betriebsdetails werden in Teil B (§08) vertieft.

| ID | Anforderung | Quelle | Prio | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| SEC-001 | Das lokale KI-Modell darf weder entscheiden noch Daten transformieren noch freigeben; es analysiert nur. | K-LP1; K-Änd; §04 SG | Must | Kein Codepfad übernimmt Modellausgaben als Entscheid, als transformierten Text oder als Berechtigung | T13, T17; Review | R0.2 | – |
| SEC-002 | Das System muss nach dem Prinzip «deny by default» arbeiten. | K-LP2 | Must | Anfrage ohne zutreffende Policy-, Routen- oder Scope-Freigabe wird abgelehnt | T03, T06, T07 | R0.1 | – |
| SEC-003 | Ohne erfolgreiche Policy-Prüfung darf keine externe Modellanfrage erfolgen. | K-LP2; §03 FC | Must | In allen Fehler- und Sperrfällen registriert der Fake Provider keinen Aufruf | T03, T16 | R0.3 | – |
| SEC-004 | Es dürfen keine ungeprüften Payloads an Provider gesendet werden. | K-LP2 | Must | Jedes an den Provider gesendete Textfeld hat Transformation und Egress-Recheck durchlaufen | T01, T08 | R0.3 | – |
| SEC-005 | Das System darf keine Telemetrie an Dritte senden. | K-LP2 | Must | Netzwerk-Canary: keine Verbindung ausser zu freigegebenen Gegenstellen | T15, T19 | R0.3 | Lesart «keine Telemetrie an Dritte»; wörtlich bleibt offen, ob sich «ungeprüften» auch auf Telemetrie und Fallbacks bezieht; Abgrenzung interne Observability: SEC-015 |
| SEC-006 | Das System darf keine automatischen Fallbacks auf andere Modelle, Provider oder Routen ausführen. | K-LP2 | Must | Providerfehler führt zu Fehlerantwort, nicht zu einer anderen Route | T10 | R0.3 | – |
| SEC-007 | Prompts und Antworten dürfen im MVP nicht persistent gespeichert werden. | K-LP3; §05 Ret | Must | Canary erscheint in keinem persistenten Speicher (DB, Zählerdienst, Dateien, Backups) | T08 | R0.3 | – |
| SEC-008 | Rohtexte dürfen nicht in Logs, Traces, Fehlern, Analytics, Caches oder Supporttools erscheinen. | K-LP3 | Must | Canary-Suche über alle sechs Senken ohne Treffer | T08, T19 | R0.3 | – |
| SEC-009 | Autorisierung muss unabhängig vom LLM durchgesetzt werden. | K-LP4; §04 SG | Must | Injection-Fixtures verändern weder Rollen/Scopes noch Policy | T13 | R0.1 | – |
| SEC-010 | Actor und Tenant müssen serverseitig aus der verifizierten Identität bestimmt werden. | §02 LC1; K-LP4; §04 SG | Must | Vom Client gelieferte Tenant-/Actor-Angaben werden ignoriert oder abgelehnt | T05 | R0.1 | – |
| SEC-011 | Der lokale Inferenzserver muss als isolierter Dienst nur im internen Netz erreichbar sein. | §02 Arch | Must | Von ausserhalb des privaten Netzes ist der Dienst nicht erreichbar | T19; Review | R0.2 | Details Teil B (§08) |
| SEC-012 | Privacy-Classifier und optionaler lokaler Generationsserver müssen getrennte Rollen und Konfigurationen haben. | §02 Arch | Must | Zwei getrennte Konfigurationseinträge; Classifier-Endpunkt ist nicht als Modellroute wählbar | Review; Integration | R0.3 | Ob getrennte Prozesse nötig sind, ist offen |
| SEC-013 | Datenebene und Admin-Ebene müssen über getrennte Routen, Berechtigungen und Netzwerkregeln geführt werden. | §02 Arch | Must | Scopes der Datenebene berechtigen zu keiner Control-Plane-Route und umgekehrt; getrennte Ingress-Regeln | T06; Review | R0.3 | Pfadschema uneinheitlich (`/v1` vs. `/api/v1`): unklar -> GAP |
| SEC-014 | Das System muss optional eine dedizierte Datenebene je Kunde ermöglichen. | §02 Arch | Should | Deployment-Variante dokumentiert und einmal nachgewiesen | Review | R0.5 | Verhältnis zu FR-043 offen: unklar -> GAP |
| SEC-015 | OpenTelemetry darf nur mit einer Metadaten-Allowlist betrieben werden. | §02 Stack | Must | Exportierte Spans/Metriken enthalten nur Allowlist-Attribute; Canary ohne Treffer | T08 | R0.5 | – |
| SEC-016 | Der Provideradapter muss für jeden Aufruf eine neue, allowlist-basierte Payload aufbauen; Client-Payloads dürfen nicht durchgereicht werden. | §02 LC6; §02 Stack | Must | Unbekannte Clientfelder erscheinen nie am Fake Provider | T07 | R0.3 | – |
| SEC-017 | Provideraufrufe müssen eine feste Endpunktkonfiguration verwenden; es darf kein Client-URL-Feld geben. | §02 LC6; §04 SG | Must | Request mit URL-/Base-URL-Feld wird abgelehnt; Ziel stammt nur aus `provider_configs` | T07 | R0.3 | – |
| SEC-018 | Egress darf nur zu freigegebenem Host und Port möglich sein (DNS-/Netzwerkregeln). | §02 LC6; §04 SG | Must | Verbindung zu nicht freigegebenem Ziel scheitert auf Netzwerkebene | T07, T15 | R0.3 | – |
| SEC-019 | Providervertrag und Modellroute müssen vor dem Versand aktiv geprüft werden. | §02 LC6 | Must | Route mit Status ungleich aktiv/freigegeben: kein Provideraufruf | T07 | R0.3 | Technische Bedeutung «Providervertrag aktiv prüfen» offen: unklar -> GAP |
| SEC-020 | Es darf kein automatischer Regionswechsel stattfinden. | §02 LC6 | Must | Bei Ausfall der konfigurierten Region: Fehler statt Wechsel | T07, T10 | R0.3 | – |
| SEC-021 | Am Ingress dürfen keine Requestbodies geloggt werden. | §02 LC1 | Must | Ingress-/Proxy-Logs enthalten keinen Canary | T08 | R0.1 | – |
| SEC-022 | Das System darf keine URLs oder Dateien aus Requests auflösen oder abrufen. | §02 LC2; §06 DP | Must | Text mit URL erzeugt keinen ausgehenden Aufruf an diese URL | T07 | R0.3 | – |
| SEC-023 | Rohe Providerfehler dürfen nicht an den Client weitergereicht werden. | §02 LC7; §06 Err | Must | Providerfehlertext mit Canary erscheint nicht in der Client-Antwort | T10 | R0.3 | – |
| SEC-024 | Rohdaten dürfen nur flüchtig im Arbeitsspeicher gehalten werden. | §02 LC8; §05 Ret | Must | Nach Request-Ende existiert keine persistente Kopie (Canary) | T08 | R0.3 | – |
| SEC-025 | Swap und Core Dumps müssen deaktiviert sein. | §02 LC8 | Must | Deployment-Konfiguration und Laufzeitprüfung bestätigen beide Einstellungen; Crash-Pfad ohne Canary | T08; Review | R0.5 | Umsetzung Teil B (§08) |
| SEC-026 | Die Dokumentation muss ausweisen, dass kein physisches RAM-Zeroing in Python garantiert wird. | §02 LC8 | Must | Restrisiko ist in der Sicherheitsdokumentation aufgeführt | Review | R0.5 | – |
| SEC-027 | Das Threat Model muss Client, IdP, Gateway, Detector, DB, Secret Store, Provider und Observability als separate Vertrauensbereiche behandeln. | §02 TB | Must | Threat Model enthält alle acht Bereiche mit Übergängen | Review | R0.1 | – |
| SEC-028 | Der Provider darf ausschliesslich transformierten Text und technische Verbindungsdaten erhalten. | §02 TB | Must | Provider-Payload enthält keine Benutzer-, Tenant- oder Request-Metadaten ausserhalb der Allowlist | T08 | R0.3 | «technische Verbindungsdaten» nicht abgegrenzt |
| SEC-029 | Admins dürfen keine Rohinhalte sehen. | §02 TB | Must | Keine Admin-Route und keine UI liefert Prompt-, Antwort- oder Treffertexte | T08; Review | R0.4 | – |
| SEC-030 | Die Dokumentation muss ausweisen, dass Software allein bei kompromittiertem Host keine Vertraulichkeit garantieren kann. | §02 TB | Must | Grenze ist in der Sicherheitsdokumentation aufgeführt | Review | R0.5 | – |
| SEC-031 | Das Threat Model muss die Schutzgüter (Rohtexte, Provider- und API-Schlüssel, Policyintegrität, Mandantenzuordnung, Auditdaten, Verfügbarkeit, Build- und Deploymentschlüssel) und die Angreifer (kompromittierte Konten, bösartige Mandanten, manipulierte Providerantworten, Insider, Lieferkettenangriffe) abdecken. | §04 SG | Must | Threat Model enthält je Schutzgut und Angreifer mindestens ein Szenario mit Kontrolle | Review | R0.1 | – |
| SEC-032 | Jede Route muss eine explizite Autorisierungsprüfung durchführen. | §04 SG | Must | Routeninventar: keine Route ohne deklarierte Berechtigung; Test je Route | T05, T06 | R0.1 | – |
| SEC-033 | Für jede Route müssen negative Cross-Tenant-Tests existieren. | §04 SG | Must | Testabdeckung = 100 % der Routen mit Ressourcenbezug | T05 | R0.1 | – |
| SEC-034 | Für alle Datenpfade müssen synthetische Canary-Tests existieren. | §04 SG | Must | Datenpfad-Inventar mit je einem Canary-Test | T08, T19 | R0.3 | – |
| SEC-035 | Ausgaben von Modellen (Classifier und Provider) müssen als untrusted behandelt werden. | §04 SG | Must | Modellausgaben werden validiert, nie ausgeführt und nie als Steuerinformation verwendet | T13, T17 | R0.2 | – |
| SEC-036 | Injection-Fixtures dürfen keinen unerlaubten Netzwerkaufruf auslösen. | §04 SG | Must | Während der Injection-Tests registriert der Egress-Monitor nur erlaubte Ziele | T13 | R0.3 | – |
| SEC-037 | Provideradapter dürfen HTTP-Redirects nicht folgen. | §04 SG | Must | Fake Provider mit 3xx: Fehlerantwort, kein Folgeaufruf | T07 | R0.3 | – |
| SEC-038 | Die lokale Route muss als getrennte private Route geführt werden. | §04 SG | Must | Lokaler Endpunkt ist nur aus dem privaten Netz erreichbar und separat konfiguriert | T07, T15 | R0.3 | – |
| SEC-039 | Provider-Schlüssel müssen in einem Secret Store bzw. KMS gehalten werden. | §04 SG; §02 Stack | Must | Datenbank und Konfigurationsdateien enthalten nur `secret_ref`, keinen Schlüssel | Review; T08 | R0.3 | Produktwahl ADR-007 |
| SEC-040 | Das System muss kurzlebige Credentials verwenden. | §04 SG | Must | Für jede Credential-Art ist eine maximale Lebensdauer festgelegt und nachgewiesen | Review | R0.5 | Welche Credentials gemeint sind, ist offen: unklar -> GAP |
| SEC-041 | Secrets müssen rotierbar sein. | §04 SG | Must | Rotationstest für Provider-Schlüssel und Pepper ohne Betriebsunterbruch dokumentiert | T12 | R0.5 | Pepper-Rotation nicht beschrieben |
| SEC-042 | Secrets dürfen nicht in Logs oder Images enthalten sein. | §04 SG | Must | Secret-Scan über Repo, Images und Logproben ohne Befund | Security-Fixture; Review | R0.1 | – |
| SEC-043 | OIDC-Tokens müssen auf Issuer, Audience, Signatur und Ablauf validiert werden. | §04 SG | Must | Je manipuliertem Merkmal: 401 | T06 | R0.1 | – |
| SEC-044 | Für Admins muss MFA gelten. | §04 SG | Must | Admin-Zugriff ohne MFA-Nachweis wird abgelehnt | T06; Review | R0.4 | Durchsetzung (IdP-Policy oder Claim-Prüfung) und Begriff «Admin» offen: unklar -> GAP |
| SEC-045 | Sessions müssen gegen CSRF geschützt sein. | §04 SG | Must | Zustandsändernder Request ohne gültiges CSRF-Merkmal wird abgelehnt | Security-Fixture | R0.4 | – |
| SEC-046 | Session-Cookies müssen sicher gesetzt sein. | §04 SG | Must | Cookies tragen Secure, HttpOnly und SameSite | Security-Fixture | R0.4 | Attribute in der Spec nicht aufgezählt |
| SEC-047 | Eine Token- und Rollenmatrix muss als Nachweis vorliegen und getestet sein. | §04 SG | Must | Matrix Rolle/Scope gegen Route liegt vor; je Zelle ein Testfall | T06 | R0.1 | Matrix ist in der Spec nicht enthalten: unklar -> GAP |
| SEC-048 | Benutzer dürfen eine Policy-Entscheidung nicht übersteuern können. | §04 SG | Must | Kein Parameter, Header oder UI-Element hebt eine Sperre auf | T13; Review | R0.3 | – |
| SEC-049 | Auditdaten müssen in einen getrennten, kontrollierten Speicher exportiert werden. | §04 SG | Must | Export in getrennten Speicher mit eigenen Zugriffsrechten nachgewiesen | T12; Review | R0.5 | Mechanismus ADR-006 |
| SEC-050 | Die Integrität der Auditdaten muss prüfbar sein. | §04 SG | Must | Integritätscheck erkennt nachträglich gelöschte oder geänderte Ereignisse | Security-Fixture | R0.5 | Verfahren nicht spezifiziert: unklar -> GAP |
| SEC-051 | Für jede Verarbeitungsstufe müssen Zeitlimits gelten. | §04 SG | Must | Überschreitung führt zu kontrolliertem Abbruch (fail-closed) | T10, T11, T16 | R0.3 | Werte nicht festgelegt |
| SEC-052 | Es müssen Concurrencylimits gelten. | §04 SG | Must | Über dem Limit: kontrollierte Ablehnung statt Überlast | T11 | R0.3 | Werte nicht festgelegt |
| SEC-053 | Quoten müssen tenantbezogen durchgesetzt werden. | §04 SG | Must | Tenant A erschöpft sein Kontingent, Tenant B bleibt unbeeinträchtigt | T11 | R0.3 | – |
| SEC-054 | Provideraufrufe müssen durch einen Circuit Breaker geschützt sein. | §04 SG | Must | Nach definierter Fehlerserie werden Aufrufe kurzzeitig abgewiesen, ohne Fallback | T10, T11 | R0.3 | Parameter nicht festgelegt |
| SEC-055 | Für jedes Release muss eine SBOM erzeugt werden. | §04 SG | Must | SBOM als CI-Artefakt vorhanden | Review | R0.1 | Details Teil B (§08 CI/CD) |
| SEC-056 | Abhängigkeiten müssen per SCA geprüft werden. | §04 SG | Must | CI bricht bei Findings über definierter Schwelle ab | Review | R0.1 | – |
| SEC-057 | Container-Images müssen signiert sein. | §04 SG | Must | Deployment akzeptiert nur signierte Images | Review | R0.5 | – |
| SEC-058 | Abhängigkeiten müssen nach Kompatibilitäts- und Lizenzcheck gepinnt sein. | §04 SG; §02 Stack | Must | Lockfile mit Hashes; Build ohne Lockfile schlägt fehl | Review | R0.1 | – |
| SEC-059 | Builds müssen eine Build Provenance erzeugen. | §04 SG | Must | Provenance-Attest je Release-Artefakt | Review | R0.5 | – |
| SEC-060 | Für Abhängigkeiten und Modelle muss ein Lizenzreview vorliegen. | §04 SG; §02 Stack | Must | Lizenzliste mit Freigabe; CI-Lizenzscan ohne unzulässige Lizenz | Review | R0.1 | – |
| SEC-061 | Die Rolle Platform operator darf Infrastruktur betreiben, aber keinen standardmässigen Zugriff auf Kundendaten haben. | §04 Rollen | Must | Operator-Identität kann ohne Supportfreigabe keine Tenant-Daten lesen | T05; Review | R0.5 | – |
| SEC-062 | Die Rolle Tenant owner muss Mandant, Mitglieder und Vertragskonfiguration verwalten können. | §04 Rollen | Must | Owner kann Mitglieder verwalten; andere Rollen erhalten 403 | T06 | R0.4 | Endpunkte für Mitglieder fehlen; «Vertragskonfiguration» offen: unklar -> GAP |
| SEC-063 | Die Rolle Policy admin darf Policy-Entwürfe erstellen; Lockerungen muss ein zweiter berechtigter Freigeber aktivieren. | §04 Rollen | Must | Policy admin kann eigenen lockernden Entwurf nicht aktivieren | T09 | R0.3 | siehe PRV-080 |
| SEC-064 | Die Rolle Auditor darf nur berechtigte Metadaten und Exporte lesen. | §04 Rollen | Must | Auditor hat nur Lesezugriff auf Audit/Usage; Mutationen ergeben 403 | T06 | R0.3 | – |
| SEC-065 | Die Rolle Member darf nur den Webchat nutzen. | §04 Rollen | Must | Member erhält auf Control-Plane-Routen ausser `/api/v1/me` 403 | T06 | R0.4 | – |
| SEC-066 | Ein Service account darf nur gemäss seinen API-Scopes und seiner Modell-Allowlist zugreifen. | §04 Rollen | Must | Aufruf eines nicht erlaubten Alias: Ablehnung, kein Provideraufruf | T06, T07 | R0.3 | Modell-Allowlist fehlt im Datenmodell `service_accounts`: unklar -> GAP |
| SEC-067 | Supportzugriff muss zeitlich begrenzt, vom Kunden genehmigt und auditiert sein und darf keine Rohtexte umfassen. | §04 Rollen | Must | Supportzugriff ohne Genehmigung scheitert; Ablauf nach Frist; `admin_events` vorhanden | T05; Review | R1.0 | Kein Datenmodell/API für Supportfreigaben: unklar -> GAP |
| SEC-068 | Im Kundenpfad darf es keine Wildcard-Rolle geben. | §04 Rollen | Must | Rollen-/Scope-Katalog enthält keine Wildcard; Test auf `*`-Scopes | Unit; Review | R0.1 | – |
| SEC-069 | API-Keys müssen zufällig mit mindestens 256 Bit Entropie erzeugt werden. | §04 Auth | Must | Erzeugung über kryptografischen Zufallsgenerator mit mindestens 32 Byte | Unit; Review | R0.1 | – |
| SEC-070 | Ein API-Key darf nur einmal angezeigt werden. | §04 Auth; §06 CP | Must | Klartext ist nach der Erstellungsantwort über keine Route abrufbar | Integration | R0.1 | – |
| SEC-071 | Von API-Keys dürfen nur Präfix und HMAC-Digest mit geschützt gehaltenem Pepper persistiert werden. | §04 Auth | Must | Tabelle `api_keys` enthält weder Klartext noch einen Digest ohne Pepper; Pepper liegt nicht in der DB | Review; Integration | R0.1 | Aufbewahrungsort des Peppers: ADR-007 |
| SEC-072 | API-Key-Digests müssen konstantzeitlich verglichen werden. | §04 Auth | Must | Vergleich nutzt konstantzeitliche Funktion | Unit; Review | R0.1 | – |
| SEC-073 | Der Widerruf eines API-Keys muss sofort wirken. | §04 Auth; §05 Ret | Must | Erster Request nach Widerruf: 401, kein Provideraufruf | T06 | R0.1 | «sofort» bei Caching zu definieren |
| SEC-074 | Die Benutzeranmeldung muss OIDC Authorization Code mit PKCE verwenden. | §04 Auth | Must | Login-Flow ohne PKCE wird nicht unterstützt | T06; Review | R0.1 | – |
| SEC-075 | Tokens dürfen nicht im localStorage gespeichert werden. | §04 Auth | Must | Browser-Storage enthält nach Login kein Token | T08 | R0.4 | Token-Aufbewahrung im Browser offen: unklar -> GAP |
| SEC-076 | Das System darf keine selbst entwickelte Passwortauthentisierung enthalten; die Anmeldung muss über einen etablierten Identity Provider erfolgen. | §02 Stack | Must | Keine Passwortfelder/-tabellen; Login nur über OIDC | Review | R0.1 | – |
| SEC-077 | Provider-Secrets müssen KMS-gestützt verschlüsselt sein. | §04 Auth | Must | Secret Store nutzt KMS-Schlüssel; Nachweis in Konfiguration | Review | R0.3 | – |
| SEC-078 | Backups müssen KMS-gestützt verschlüsselt sein. | §04 Auth; §05 Ret | Must | Backup ist ohne Schlüssel nicht lesbar; Restore-Test dokumentiert | T12 | R0.5 | – |
| SEC-079 | Zugriffe auf Schlüssel und Secrets müssen dem Least-Privilege-Prinzip folgen. | §04 Auth | Must | Nur der Provider Router kann Provider-Secrets lesen | Review | R0.3 | Geltungsbereich in der Spec nicht abgegrenzt |
| SEC-080 | Verbindungen müssen TLS 1.2 oder höher verwenden (bevorzugt 1.3). | §04 Auth; §02 LC1 | Must | TLS 1.0/1.1 werden am Ingress abgelehnt | Security-Fixture | R0.5 | – |
| SEC-081 | Interne Verbindungen müssen je nach Deployment durch mTLS oder Netzwerkisolation geschützt sein. | §04 Auth | Must | Je Deployment-Variante ist die gewählte Massnahme dokumentiert und geprüft | Review | R0.5 | «nach Deployment» lässt Wahl offen: unklar -> GAP |
| SEC-082 | Client-Credentials dürfen nicht an den Provider durchgereicht werden; ein Provider-Key darf nie als Client-Credential dienen. | §04 Auth; §06 Allg | Must | `Authorization`-Header des Clients erscheint nie am Fake Provider | T07, T08 | R0.3 | – |
| SEC-083 | Audit-Ereignisse dürfen ausschliesslich die Allowlist-Felder request_id, tenant_id, pseudonymer actor_id, Zeit, policy_version, action, Kategorienzählung, route, status, latency sowie Tokens/Kosten (sofern verfügbar) enthalten. | §04 Audit | Must | Schema der Audit-Ereignisse enthält nur diese Felder | T08; Unit | R0.3 | Pseudonymisierungsverfahren für actor_id offen; Tokens/Kosten fehlen in `request_events`: unklar -> GAP |
| SEC-084 | Audit und Logs dürfen keine Treffertexte, Prompt-Hashes, Header, Querystrings oder Stacktraces mit Payload enthalten. | §04 Audit | Must | Canary-/Mustersuche über Audit und Logs ohne Treffer | T08 | R0.3 | – |
| SEC-085 | Zugriffe auf das Audit müssen selbst protokolliert werden. | §04 Audit | Must | Jeder Lese- und Exportzugriff erzeugt ein `admin_events`-Ereignis | Integration | R0.3 | – |
| SEC-086 | Ist der Auditstart nicht verfügbar, darf keine externe Anfrage erfolgen. | §04 Audit | Must | Audit-Speicher nicht erreichbar: kein Provideraufruf | T03 | R0.3 | Fehlercode nicht festgelegt |
| SEC-087 | Bei einem Auditabschlussfehler nach Versand darf die Antwort nicht freigegeben werden. | §04 Audit | Must | Provozierter Abschlussfehler: Client erhält Fehler statt Antwort | T14 | R0.3 | – |
| SEC-088 | Bei einem Auditabschlussfehler muss ein Alarm ausgelöst werden. | §04 Audit | Must | Alarmereignis wird im Test ausgelöst und nachgewiesen | T14 | R0.5 | Alarmkanal Teil B (§08) |
| SEC-089 | Das Start-Ereignis muss vor dem Versand geschrieben sein und bei Abschlussfehler zur Rekonstruktion erhalten bleiben. | §04 Audit | Must | Start-Ereignis ist nach provoziertem Abschlussfehler vorhanden | T14 | R0.3 | – |
| SEC-090 | Der Auditabschluss muss geschrieben sein, bevor die gefilterte Antwort zurückgegeben wird. | §02 LC8 | Must | Reihenfolge Abschlussereignis vor Response im Test nachgewiesen | T14; Integration | R0.3 | – |
| SEC-091 | Vor dem Pilot müssen Incident-Verantwortliche und Kontaktkanal benannt sein. | §04 IR | Must | Dokument mit Rollen und Kanal liegt vor | Review | R1.0 | nur Rollen, keine Personendaten im Repo |
| SEC-092 | Eine betroffene Route muss im Verdachtsfall abgeschaltet werden können. | §04 IR | Must | Deaktivierte Route lehnt ab dem nächsten Request ab | T07; Integration | R0.3 | Runbook Teil B (§08) |
| SEC-093 | Der Incident-Prozess muss Schlüsselwiderruf, Sicherung der Metadaten, Ermittlung von Umfang und Empfängern, unverzügliche Kundeninformation gemäss Vertrag/Anwendbarkeit und die Bewertung von Meldepflichten durch Datenschutzverantwortliche umfassen. | §04 IR | Must | Runbook enthält alle fünf Schritte; Tabletop-Übung dokumentiert | Review | R1.0 | rechtliche Einordnung Teil B (§09) |
| SEC-094 | Für Forensik dürfen nachträglich keine Rohtexte gesammelt werden. | §04 IR | Must | Kein Debug-/Forensikmodus mit Inhaltsaufzeichnung im Produkt | Review | R0.5 | – |
| SEC-095 | Ein Wiederanlauf nach einem Vorfall darf nur mit Freigabe und dokumentiertem Fix erfolgen. | §04 IR | Must | Runbook verlangt Freigabeeintrag vor Reaktivierung | Review | R1.0 | – |
| SEC-096 | Die Dokumentation muss ausweisen, dass das Gateway keine Datenlecks ausserhalb seiner Pfade und keine semantisch unerkannten Geheimnisse verhindert und OWASP-Risiken nur teilweise abdeckt. | §04 Grenzen | Must | Abschnitt «Grenzen» der Sicherheitsdokumentation enthält die drei Aussagen | Review | R0.5 | direkte Drittanbieter-Aufrufe: CON-015 |
| SEC-097 | Vor dem produktiven Pilot muss ein unabhängiger Pentest durchgeführt werden. | §04 Grenzen | Must | Pentest-Bericht und Fixliste liegen vor | Review | R1.0 | Gate-Details Teil B (§10) |
| SEC-098 | Der Web-Server des Frontends darf keine Chat-Inhalte persistent protokollieren. | §02 Stack | Must | Server- und Access-Logs des Frontends enthalten keinen Canary | T08 | R0.4 | – |

## 6. Persistenz und Datenmodell (DAT) — Master v0.2 §05

Der Tabellenentwurf der Spec nennt «wesentliche Felder»; Typen, Fremdschlüssel und Constraints sind laut Spec im ersten Sprint zu konkretisieren (DAT-006).

| ID | Anforderung | Quelle | Prio | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| DAT-001 | Persistente Daten müssen in PostgreSQL gespeichert werden. | §05 DM; §02 Stack | Must | Einziger persistenter Fachdatenspeicher ist PostgreSQL | Review | R0.1 | Stack ist Vorschlag; RLS-Invarianten setzen PostgreSQL voraus (ADR-005) |
| DAT-002 | Primärschlüssel müssen UUIDs sein. | §05 DM | Must | Alle `id`-Spalten haben Typ `uuid` | Integration | R0.1 | – |
| DAT-003 | Zeitstempel müssen in UTC gespeichert werden. | §05 DM | Must | Alle Zeitspalten sind `timestamptz`; Anwendung schreibt UTC | Integration | R0.1 | – |
| DAT-004 | Alle mandantenbezogenen Zeilen müssen eine explizite `tenant_id` tragen. | §05 DM | Must | Schema-Test: jede Tabelle ausser `tenants` und `identities` hat `tenant_id NOT NULL` | Integration; T05 | R0.1 | – |
| DAT-005 | Die Datenbank darf keine Textpayloads enthalten. | §05 DM | Must | Kein Feld nimmt Prompt-, Antwort- oder Treffertext auf; Canary nicht in DB/Backups | T08 | R0.1 | Mandantenspezifische Muster in `definition_json` könnten vertraulich sein: unklar -> GAP |
| DAT-006 | Typen, Fremdschlüssel und Constraints des Tabellenentwurfs müssen im ersten Sprint konkretisiert werden. | §05 DM | Must | Migrationen mit vollständigem DDL liegen reviewed vor | Review | R0.1 | – |
| DAT-007 | Die Tabelle `tenants` muss mindestens id, slug, status, created_at, retention_days enthalten. | §05 DM | Must | Migration enthält die Felder | Integration | R0.1 | Ein `retention_days` für mehrere Aufbewahrungsklassen: unklar -> GAP |
| DAT-008 | Die Tabelle `identities` muss mindestens id, oidc_issuer, oidc_subject, status enthalten. | §05 DM | Must | Migration enthält die Felder; (issuer, subject) eindeutig | Integration | R0.1 | Eindeutigkeit ist Ableitung |
| DAT-009 | Die Tabelle `memberships` muss mindestens tenant_id, identity_id, role, status enthalten. | §05 DM | Must | Migration enthält die Felder | Integration | R0.1 | Wertebereich `role` nicht definiert |
| DAT-010 | Die Tabelle `teams` muss mindestens tenant_id, id, name enthalten. | §05 DM | Must | Migration enthält die Felder | Integration | R0.1 | – |
| DAT-011 | Die Tabelle `team_members` muss mindestens tenant_id, team_id, identity_id enthalten. | §05 DM | Must | Migration enthält die Felder | Integration | R0.1 | – |
| DAT-012 | Die Tabelle `service_accounts` muss mindestens tenant_id, id, name, scopes, status enthalten. | §05 DM | Must | Migration enthält die Felder | Integration | R0.1 | – |
| DAT-013 | Die Tabelle `api_keys` muss mindestens tenant_id, id, service_account_id, prefix, digest, expires_at, revoked_at enthalten. | §05 DM | Must | Migration enthält die Felder; kein Klartextfeld | Integration | R0.1 | – |
| DAT-014 | Die Tabelle `provider_configs` muss mindestens tenant_id, id, adapter_type, secret_ref, endpoint_ref, region_claim, approved_at, status enthalten. | §05 DM | Must | Migration enthält die Felder; kein Secret-Feld | Integration | R0.3 | – |
| DAT-015 | Die Tabelle `model_routes` muss mindestens tenant_id, id, provider_id, alias, model_id, data_class_limit, status enthalten. | §05 DM | Must | Migration enthält die Felder | Integration | R0.3 | Semantik `data_class_limit` nicht definiert: unklar -> GAP |
| DAT-016 | Die Tabelle `policies` muss mindestens tenant_id, id, version, definition_json, created_by, created_at, digest enthalten. | §05 DM | Must | Migration enthält die Felder; UPDATE auf Policy-Zeilen ist unterbunden | Integration; T09 | R0.2 | – |
| DAT-017 | Die Tabelle `policy_activations` muss mindestens tenant_id, scope_id, policy_id, approved_by, active_from, revoked_at enthalten. | §05 DM | Must | Migration enthält die Felder | Integration | R0.2 | Bedeutung `scope_id` nicht definiert: unklar -> GAP |
| DAT-018 | Die Tabelle `request_events` muss mindestens tenant_id, id, request_id, event_type, actor_ref, policy_id, route_id, decision, category_counts, status, latency_ms, created_at enthalten. | §05 DM | Must | Migration enthält die Felder; keine Freitextspalte | Integration; T08 | R0.3 | Werte `event_type`/`decision`/`status` nicht definiert |
| DAT-019 | Die Tabelle `usage_daily` muss mindestens tenant_id, day, route_id, requests, tokens_in, tokens_out, estimated_cost_minor, currency enthalten. | §05 DM | Must | Migration enthält die Felder | Integration | R0.3 | – |
| DAT-020 | Die Tabelle `admin_events` muss mindestens tenant_id, id, actor_ref, action, resource_id, safe_metadata, created_at enthalten. | §05 DM | Must | Migration enthält die Felder; `safe_metadata` gegen Allowlist validiert | Integration | R0.3 | Allowlist für `safe_metadata` nicht definiert |
| DAT-021 | Die Tabelle `deletion_jobs` muss mindestens tenant_id, id, scope, status, requested_at, completed_at enthalten. | §05 DM | Must | Migration enthält die Felder | Integration | R0.5 | – |
| DAT-022 | Mandantenbezogene Tabellen müssen einen Primär- oder Unique-Schlüssel über (tenant_id, id) haben. | §05 TE | Must | Schema-Test je Tabelle | Integration | R0.1 | – |
| DAT-023 | Tenantbezogene Referenzen müssen als zusammengesetzte Fremdschlüssel inklusive tenant_id umgesetzt sein. | §05 TE; §04 SG | Must | Einfügen einer Referenz auf eine Zeile eines anderen Tenants scheitert am Constraint | T05 | R0.1 | – |
| DAT-024 | Globale Identitäten dürfen nur für den Auth-Service sichtbar sein. | §05 TE | Must | Nur die Auth-DB-Rolle kann `identities` lesen | Integration; T05 | R0.1 | «Auth-Service» im Monolithen nicht definiert: unklar -> GAP |
| DAT-025 | Row Level Security muss auf allen mandantenbezogenen Tabellen mit `ENABLE` und `FORCE` aktiv sein. | §05 TE; §04 SG; K-LP4 | Must | Katalogabfrage: `relrowsecurity` und `relforcerowsecurity` sind für alle mandantenbezogenen Tabellen wahr | T05 | R0.1 | – |
| DAT-026 | App-DB-Rollen dürfen weder Owner der Tabellen sein noch `BYPASSRLS` besitzen. | §05 TE | Must | Katalogabfrage bestätigt beide Eigenschaften | Integration | R0.1 | – |
| DAT-027 | Migrationen müssen über eine getrennte DB-Rolle laufen. | §05 TE | Must | App-Rolle kann kein DDL ausführen | Integration | R0.1 | – |
| DAT-028 | Der Tenant-Kontext muss innerhalb jeder Transaktion per `SET LOCAL` bzw. `set_config` aus der verifizierten Identität gesetzt werden, nie aus einem Clientwert. | §05 TE | Must | Code-Review und Test: Kontextquelle ist ausschliesslich die Auth-Schicht | T05 | R0.1 | – |
| DAT-029 | Fehlt der Tenant-Kontext, darf kein Zugriff auf mandantenbezogene Zeilen möglich sein. | §05 TE | Must | Abfrage ohne gesetzten Kontext liefert keine Zeile bzw. Fehler | T05 | R0.1 | – |
| DAT-030 | Connection-Pooling und Background-Jobs müssen explizit auf Tenant-Isolation getestet werden. | §05 TE | Must | Tests mit Poolwechsel und Jobs zeigen kein Kontext-Leck | T05 | R0.1 | – |
| DAT-031 | App-Autorisierung muss zusätzlich zur DB-Isolation greifen; RLS ersetzt keine Scopes. | §05 TE | Must | Innerhalb eines Tenants verhindert fehlender Scope den Zugriff (403) | T06 | R0.1 | – |
| DAT-032 | Audit-Ereignisse müssen über eine getrennte Schreibrolle ohne UPDATE- und DELETE-Rechte geschrieben werden. | §05 TE; §04 SG | Must | UPDATE/DELETE auf Audit-Tabellen mit der Schreibrolle scheitert | Security-Fixture; T12 | R0.3 | – |
| DAT-033 | Retention-Löschungen müssen über eine eng begrenzte Maintenance-Rolle erfolgen. | §05 TE | Must | Nur die Maintenance-Rolle kann abgelaufene Audit-Zeilen löschen | Integration | R0.5 | – |
| DAT-034 | Tenantübergreifende Auswertungen dürfen nur aggregiert und autorisiert erfolgen. | §05 TE | Must | Kein tenantübergreifender Zugriff auf Einzelzeilen; Aggregat nur für berechtigte Plattformrolle | T05; Review | R0.5 | Mindestaggregation nicht definiert |
| DAT-035 | Es müssen Indizes auf (tenant_id, created_at), (tenant_id, request_id) und (tenant_id, alias) bestehen. | §05 TE | Must | Migration enthält die Indizes | Integration | R0.3 | – |
| DAT-036 | Je Scope darf höchstens eine aktive Policy-Version existieren. | §05 TE | Must | Zweite gleichzeitige Aktivierung scheitert am Unique-Constraint | T09 | R0.2 | – |
| DAT-037 | Audit-Tabellen müssen bei Bedarf partitionierbar sein. | §05 TE | Should | Partitionierungskonzept dokumentiert | Analyse | R0.5 | «nach Bedarf» |
| DAT-038 | Retention-Löschungen dürfen keinen tenantübergreifenden Datenverlust verursachen. | §05 TE | Must | Löschlauf für Tenant A verändert keine Zeile von Tenant B | T12; Integration | R0.5 | – |
| DAT-039 | Rohprompt, Antwort und Mapping müssen eine Retention von 0 Tagen haben (flüchtig). | §05 Ret | Must | Canary in keinem persistenten Speicher | T08 | R0.3 | – |
| DAT-040 | Request- und Admin-Audit müssen standardmässig 90 Tage aufbewahrt werden; die Frist muss nach Zweck konfigurierbar sein. | §05 Ret | Must | Ereignisse älter als die konfigurierte Frist werden gelöscht | Integration | R0.5 | Wert ist Startvorschlag (A-07) |
| DAT-041 | Usage-Aggregate müssen 12 Monate aufbewahrt werden. | §05 Ret | Must | Aggregate älter als 12 Monate werden gelöscht | Integration | R0.5 | Wert ist Startvorschlag (A-07) |
| DAT-042 | Rechnungsdaten müssen separat nach gesetzlichen Pflichten aufbewahrt werden. | §05 Ret | Must | Aufbewahrungskonzept für Rechnungsdaten liegt vor | Review | R1.0 | Rechnungsdaten sind im Datenmodell nicht vorgesehen: unklar -> GAP |
| DAT-043 | Backups müssen 30 Tage aufbewahrt und verschlüsselt werden. | §05 Ret | Must | Backup-Konfiguration und Verschlüsselungsnachweis | T12 | R0.5 | Wert ist Startvorschlag (A-07) |
| DAT-044 | Nach einem Restore müssen Löschaufträge erneut angewendet werden. | §05 Ret | Must | Restore-Test: zuvor gelöschter Tenant ist nach Restore wieder gelöscht | T12 | R0.5 | – |
| DAT-045 | Für das Offboarding muss ein Deletion Job bestehen. | §05 Ret | Must | Deletion Job entfernt alle Zeilen des Tenants und endet mit Status «abgeschlossen» | T12 | R0.5 | Auslösender Endpunkt fehlt im API-Vertrag: unklar -> GAP |
| DAT-046 | Der Widerruf von Zugängen muss sofort wirken. | §05 Ret | Must | Deaktivierte Membership bzw. widerrufener Key wird beim nächsten Request abgelehnt | T06 | R0.1 | – |
| DAT-047 | Löschungen müssen gemäss Vertrag und Legal Holds erfolgen und bestätigt dokumentiert werden. | §05 Ret | Must | Abschluss des Deletion Jobs ist dokumentiert; Legal Hold verhindert Löschung | T12; Review | R1.0 | Legal Hold ist nicht modelliert: unklar -> GAP |
| DAT-048 | Das Audit darf keine patienten- oder kundenspezifischen Identifikatoren enthalten. | §05 Ret | Must | Audit-Schema enthält nur Allowlist-Felder (SEC-083); Canary ohne Treffer | T08 | R0.3 | – |
| DAT-049 | Ein Redis-kompatibler Dienst darf nur für Zähler und Rate Limits verwendet werden und keine Promptdaten enthalten. | §02 Stack | Must | Schlüsselraum enthält nur Zähler; Canary ohne Treffer | T08 | R0.3 | Dienst selbst ist Vorschlag (Charter H6) |

## 7. API-Vertrag (API) — Master v0.2 §06, §02 Request Lifecycle

| ID | Anforderung | Quelle | Prio | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| API-001 | Die API muss eine versionierte REST/JSON-API sein. | §06 Allg | Must | Alle Fachrouten tragen eine Version im Pfad | Review | R0.1 | – |
| API-002 | Der API-Vertrag muss als OpenAPI 3.1 im Repo liegen und verbindlich sein. | §06 Allg | Must | OpenAPI-Datei unter `packages/contracts`; Contract-Test gegen Implementierung grün | Integration | R0.1 | – |
| API-003 | Der OpenAPI-Vertrag muss vor der Implementation reviewt werden. | §06 Allg | Must | Review-Freigabe liegt vor dem ersten Implementations-PR vor | Review | R0.1 | – |
| API-004 | Beispiele im Vertrag müssen synthetisch sein. | §06 Allg | Must | Beispiele nutzen nur künstliche Daten (z. B. `example.test`) | Review | R0.1 | – |
| API-005 | Unbekannte Felder und unbekannte Parameter müssen abgelehnt werden. | §06 Allg; §06 DP; §02 LC2 | Must | Request mit zusätzlichem Feld: 400 INVALID_REQUEST, kein Provideraufruf | T07 | R0.1 | Positivliste der zulässigen Parameter fehlt: unklar -> GAP |
| API-006 | Doppelte JSON-Schlüssel müssen abgelehnt werden. | §06 Allg | Must | Body mit doppeltem Schlüssel: 400 | Unit; T07 | R0.1 | – |
| API-007 | Die Authentisierung muss über `Authorization: Bearer <gateway-token>` erfolgen. | §06 Allg; §02 LC1 | Must | Fehlender oder ungültiger Token: 401 | T06 | R0.1 | Token-Art für OIDC-Benutzer/Webchat offen: unklar -> GAP |
| API-008 | Die `request_id` muss vom Server erzeugt werden. | §06 Allg | Must | Vom Client gelieferte IDs werden nicht übernommen | Unit | R0.1 | – |
| API-009 | `POST /v1/chat/completions` muss als begrenzte OpenAI-kompatible Text-Schnittstelle bereitgestellt werden. | §06 DP; §01 Pers | Must | Beispielrequest der Spec liefert Antwort im Format gemäss API-024 | E2E | R0.3 | – |
| API-010 | Es darf keine vollständige OpenAI-Kompatibilität behauptet werden. | §06 DP | Must | Dokumentation listet unterstützte und nicht unterstützte Felder | Review | R0.3 | – |
| API-011 | In `messages` dürfen nur die Rollen user und assistant akzeptiert werden. | §06 DP | Must | Andere Rolle: 400 | T07; Unit | R0.1 | – |
| API-012 | Eine Systemvorlage darf nur optional und serverseitig ausgewählt verwendet werden. | §06 DP | Must | Systemtext stammt ausschliesslich aus serverseitiger Konfiguration | Integration | R0.3 | Verwaltung/Datenmodell der Vorlagen fehlt: unklar -> GAP |
| API-013 | Clientseitige system- oder developer-Rollen müssen im MVP abgelehnt werden. | §06 DP | Must | Nachricht mit `role: system` oder `developer`: 400 | T07 | R0.1 | – |
| API-014 | `stream` muss `false` sein; `stream: true` muss abgelehnt werden. | §06 DP; §02 LC7 | Must | `stream: true`: 400 | T07 | R0.1 | Verhalten bei fehlendem Feld offen (GAP-RA-31) |
| API-015 | `tools` und `function_call` müssen abgelehnt werden. | §06 DP | Must | Request mit einem der Felder: 400 | T07, T13 | R0.1 | – |
| API-016 | Bilder und Dateien müssen abgelehnt werden. | §06 DP | Must | Nicht-Text-Inhaltsteile: 400 | T07 | R0.1 | – |
| API-017 | URLs als Abrufauftrag müssen abgelehnt werden. | §06 DP | Must | Felder/Inhaltsteile, die einen Abruf verlangen: 400 | T07 | R0.1 | Abgrenzung zu URLs im Text (zulässig, SEC-022) |
| API-018 | Ein `response_format` ausser Text muss abgelehnt werden. | §06 DP | Must | `response_format` mit JSON-Modus: 400 | T07 | R0.1 | – |
| API-019 | `max_tokens` darf höchstens 2048 betragen. | §06 DP | Must | `max_tokens: 2049`: 400 | Unit; T11 | R0.1 | Startlimit (A-08); Default bei fehlendem Wert offen (GAP-RA-31) |
| API-020 | Ein Request darf höchstens 30 Nachrichten enthalten. | §06 DP | Must | 31 Nachrichten: 400 | Unit; T11 | R0.1 | Startlimit (A-08) |
| API-021 | Die Payload darf höchstens 64 KiB gross sein. | §06 DP; §02 LC1 | Must | Body über 64 KiB: 413 PAYLOAD_TOO_LARGE vor der Verarbeitung | T11 | R0.1 | Startlimit (A-08) |
| API-022 | Die Limits aus API-019 bis API-021 müssen konfigurierbar sein. | §06 DP | Must | Geänderte Konfiguration wirkt ohne Codeänderung | Integration | R0.1 | Konfigurationsebene (Plattform/Tenant) offen |
| API-023 | Für Kontext und Tokens der Eingabe muss ein Limit gelten. | §02 LC2 | Must | Eingabe über dem Limit wird abgelehnt | T11, T18 | R0.2 | Wert und Zählverfahren nicht definiert: unklar -> GAP |
| API-024 | Die Erfolgsantwort muss das Format `chat.completion` mit id, object, created, model, choices[index, message{role, content}, finish_reason] haben. | §06 DP | Must | Antwort validiert gegen das OpenAPI-Schema; `model` ist der Alias | Integration | R0.3 | aus Beispiel abgeleitet; Umgang mit `finish_reason` ungleich `stop` und Bezug von `id` zur `request_id` offen: unklar -> GAP |
| API-025 | Die Antwort muss den Header `X-Request-Id` tragen. | §06 DP | Must | Header vorhanden und identisch mit Audit-`request_id` | Integration | R0.1 | – |
| API-026 | Die Antwort muss den Header `X-Privacy-Decision` tragen. | §06 DP | Must | Header vorhanden; Wert entspricht dem Audit-Entscheid | Integration | R0.3 | Wertebereich nicht definiert: unklar -> GAP |
| API-027 | Die Antwort muss den Header `X-Policy-Version` tragen. | §06 DP | Must | Header vorhanden; Wert entspricht der angewendeten Version | T09 | R0.3 | – |
| API-028 | Die Antwort muss den Header `Cache-Control: no-store` tragen. | §06 DP | Must | Header auf allen Data-Plane-Antworten inklusive Fehlern | Integration; T08 | R0.1 | Geltung für Control Plane offen |
| API-029 | `usage` darf nur enthalten sein, wenn der Provider die Werte liefert; sonst muss das Feld entfallen. | §06 DP | Must | Fake Provider ohne Usage: Feld fehlt in der Antwort | Integration | R0.3 | – |
| API-030 | Der Webchat muss einen Hinweis auf erfolgte Transformation anzeigen und darf keine Rohwerte in der Antwort zeigen. | §06 DP | Must | UI zeigt Hinweis bei Entscheid ungleich ALLOW | E2E | R0.4 | Details Teil B (§07) |
| API-031 | `POST /api/v1/privacy/preview` muss für synthetische Testtexte oder explizit erlaubte lokale Low-Risk-Textvorschau bereitstehen. | §06 DP | Should | Aufruf liefert Entscheid für synthetischen Text | Integration | R0.4 | Prio aus P10 (Dry-run) abgeleitet, Endpunkt steht aber im MVP-Vertrag: unklar -> GAP |
| API-032 | Die Preview darf keinen Provideraufruf auslösen. | §06 DP | Must | Fake Provider registriert bei Preview keinen Aufruf | T07 | R0.4 | gilt, sobald API-031 umgesetzt ist |
| API-033 | Die Preview darf nichts persistieren. | §06 DP | Must | Canary im Preview-Text in keinem Speicher | T08 | R0.4 | Audit-Metadaten für Preview offen |
| API-034 | Die Preview-Antwort darf nur `decision`, `category_counts` und bei nicht blockiertem Ergebnis `transformed_text` enthalten, keine Treffer-Rohwerte. | §06 DP | Must | Antwortschema enthält nur diese Felder | Integration | R0.4 | – |
| API-035 | Die Preview muss rate-limited sein. | §06 DP | Must | Überschreitung: 429 | T11 | R0.4 | – |
| API-036 | Die Preview muss einen separaten Scope erfordern und darf kein allgemeines Detektions-Orakel für Unberechtigte sein. | §06 DP | Must | Ohne Preview-Scope: 403 | T06 | R0.4 | Scope-Name nicht definiert |
| API-037 | `GET /v1/models` darf nur die für den Actor freigegebenen Aliases liefern. | §06 DP | Must | Actor ohne Freigabe für Alias X sieht X nicht | T05, T06 | R0.3 | – |
| API-038 | `GET /v1/models` darf weder Secrets noch echte Endpunkte liefern. | §06 DP | Must | Antwortschema enthält nur Alias-Angaben | Integration | R0.3 | – |
| API-039 | `GET /api/v1/me` muss die eigenen Mitgliedschaften und Berechtigungen liefern. | §06 CP | Must | Antwort enthält nur Daten der aufrufenden Identität | Integration; T05 | R0.1 | – |
| API-040 | `GET /api/v1/policies` muss den Scope `policy:read` erfordern und Cursor-Pagination bieten. | §06 CP | Must | Ohne Scope: 403; Paginierung über Cursor | T06; Integration | R0.3 | Seitengrösse nicht definiert |
| API-041 | `POST /api/v1/policies` muss den Scope `policy:write` erfordern und einen unveränderlichen Entwurf anlegen. | §06 CP | Must | Angelegte Policy ist nicht änderbar; neue Änderung erzeugt neue Version | T09 | R0.3 | «immutable draft» begrifflich widersprüchlich: unklar -> GAP |
| API-042 | `POST /api/v1/policies/{id}/activate` muss den Scope `policy:approve` und bei Lockerung eine getrennte Freigabe erfordern. | §06 CP | Must | Lockernde Aktivierung durch den Ersteller: 403 | T09 | R0.3 | – |
| API-043 | `GET /api/v1/audit/events` muss den Scope `audit:read` erfordern sowie Filter nach Zeit, Action und Route und Cursor-Pagination bieten. | §06 CP | Must | Filter und Cursor funktionieren; ohne Scope: 403 | T05, T06 | R0.3 | – |
| API-044 | `GET /api/v1/usage` muss den Scope `usage:read` erfordern und nur aggregierte Werte liefern. | §06 CP | Must | Antwort enthält keine Werte je Person | Integration | R0.3 | – |
| API-045 | `POST /api/v1/service-accounts` muss den Scope `service:manage` erfordern. | §06 CP | Must | Ohne Scope: 403 | T06 | R0.1 | – |
| API-046 | `POST /api/v1/service-accounts/{id}/keys` muss den Scope `keys:manage` erfordern und das Secret einmalig zurückgeben. | §06 CP | Must | Secret nur in dieser Antwort enthalten | Integration | R0.1 | – |
| API-047 | `DELETE /api/v1/keys/{id}` muss den Scope `keys:manage` erfordern und den Key widerrufen. | §06 CP | Must | Danach ergibt der Key 401 | T06 | R0.1 | – |
| API-048 | `GET /api/v1/provider-configs` muss den Scope `provider:manage` erfordern und darf keine Secrets liefern. | §06 CP | Must | Antwort enthält höchstens `secret_ref` | Integration | R0.3 | – |
| API-049 | `POST /api/v1/provider-configs` muss den Scope `provider:manage` erfordern und das Secret write-only im Secret Store ablegen. | §06 CP | Must | Secret ist nach dem Anlegen nicht mehr lesbar; DB enthält nur Referenz | Integration; T08 | R0.3 | Freigabeschritt (`approved_at`) nicht beschrieben |
| API-050 | `GET /health/live` und `GET /health/ready` müssen intern bereitstehen und dürfen keine Konfigurationsdetails liefern. | §06 CP | Must | Antwort enthält nur Status; von extern nicht erreichbar | Integration; Review | R0.1 | – |
| API-051 | Der Tenant muss aus validierter Membership bzw. Serviceidentität bestimmt werden. | §06 CP | Must | siehe FR-011 | T05 | R0.1 | – |
| API-052 | Bei mehreren Tenants einer Identität darf nur eine explizite Auswahl mit serverseitiger Prüfung gelten. | §06 CP | Must | Auswahl eines Tenants ohne Membership: 403 bzw. 404 | T05 | R0.1 | Auswahlmechanismus nicht definiert: unklar -> GAP |
| API-053 | Jede `resource_id` muss gegen IDOR geschützt sein. | §06 CP; §04 SG | Must | Zugriff auf ID eines anderen Tenants: 404, keine Metadatenlecks | T05 | R0.1 | – |
| API-054 | Mutationen müssen auditiert werden. | §06 CP | Must | Jede zustandsändernde Route erzeugt ein `admin_events`-Ereignis | Integration | R0.3 | – |
| API-055 | Veränderbare Ressourcen müssen Nebenläufigkeit über Version/If-Match absichern. | §06 CP | Must | Veraltete Version: Ablehnung ohne Änderung | Integration | R0.3 | Statuscode (409/412) nicht im Fehlervertrag: unklar -> GAP |
| API-056 | Es darf keinen generischen Proxy-Endpunkt geben. | §06 CP; §01 NZ | Must | Routeninventar enthält keinen Pass-through-Pfad | Review; T07 | R0.3 | – |
| API-057 | Fehler müssen als JSON-Objekt `error` mit den Feldern `code`, `message` und `request_id` geliefert werden. | §06 Err; §01 Pers | Must | Alle Fehlerantworten validieren gegen dieses Schema | Integration | R0.1 | weicht vom OpenAI-Fehlerobjekt ab (dort `message`, `type`, `param`, `code`; geprüft am offiziellen Python-SDK, https://raw.githubusercontent.com/openai/openai-python/main/src/openai/types/shared/error_object.py, Abruf 14.12.2026) |
| API-058 | Ungültige Requests müssen 400 INVALID_REQUEST ergeben. | §06 Err | Must | Schemaverletzung: 400 | T07 | R0.1 | – |
| API-059 | Fehlende oder ungültige Authentisierung muss 401 UNAUTHENTICATED ergeben. | §06 Err | Must | Abgelaufener Token, widerrufener Key: 401 | T06 | R0.1 | – |
| API-060 | Fehlende Berechtigung muss 403 FORBIDDEN ergeben. | §06 Err | Must | Falscher Scope: 403 FORBIDDEN | T06 | R0.1 | – |
| API-061 | Eine Policy-Sperre muss 403 POLICY_BLOCKED ergeben. | §06 Err | Must | BLOCK-Fixture: 403 POLICY_BLOCKED mit neutraler Meldung | T01 | R0.3 | Abgrenzung zu 503 bei Fail-closed-Fällen offen: unklar -> GAP |
| API-062 | Fremde Ressourcen müssen 404 NOT_FOUND ergeben. | §06 Err | Must | ID eines anderen Tenants: 404 statt 403 | T05 | R0.1 | – |
| API-063 | Zu grosse Payloads müssen 413 PAYLOAD_TOO_LARGE ergeben. | §06 Err | Must | siehe API-021 | T11 | R0.1 | – |
| API-064 | Rate-Limit-Überschreitungen müssen 429 RATE_LIMITED mit `Retry-After` ergeben. | §06 Err | Must | Header `Retry-After` vorhanden | T11 | R0.3 | Budgeterschöpfung hat keinen eigenen Code |
| API-065 | Providerfehler müssen 502 PROVIDER_ERROR ergeben. | §06 Err | Must | Fake Provider mit 500 oder ungültiger Antwort: 502 ohne Providertext | T10 | R0.3 | – |
| API-066 | Eine nicht verfügbare Privacy-Prüfung muss 503 PRIVACY_UNAVAILABLE ergeben. | §06 Err | Must | Detector down/Timeout: 503, kein Provideraufruf | T03, T16 | R0.3 | – |
| API-067 | Provider-Timeouts müssen 504 PROVIDER_TIMEOUT ergeben. | §06 Err | Must | Fake Provider antwortet nicht: 504 | T10 | R0.3 | – |
| API-068 | Fehlerantworten dürfen keine Rohpayloads enthalten. | §06 Err | Must | Canary erscheint in keiner Fehlerantwort | T08 | R0.1 | Providertexte: SEC-023 |
| API-069 | Nach unklarem Providerzustand darf nicht automatisch wiederholt werden. | §06 Err | Must | Timeout nach Versand: genau ein Aufruf am Fake Provider | T10 | R0.3 | – |
| API-070 | Vor dem Versand darf eine begrenzte Wiederholung nur für eindeutig nicht gesendete Requests erfolgen. | §06 Err | Must | Verbindungsfehler vor Versand: höchstens N Versuche; danach Fehler | T10 | R0.3 | N und Kriterium «eindeutig nicht gesendet» offen |
| API-071 | Im MVP darf es keinen persistenten Response-Idempotency-Cache geben. | §06 Err | Must | Kein Speicher für Antworten; Wiederholung führt zu neuem Provideraufruf | T08; Review | R0.3 | – |
| API-072 | Die Dokumentation muss auf mögliche Doppelabrechnung bei Client-Retry hinweisen. | §06 Err | Must | Hinweis in der API-Dokumentation | Review | R0.3 | – |

## 8. Abbildung P01 bis P11 auf Anforderungen

Primäre Anforderungen zerlegen die P-Zeile direkt; konkretisierende Anforderungen stammen aus §02 bis §06.

| P | Prio | Inhalt (gekürzt) | Primäre Anforderungen | Konkretisierende Anforderungen |
|---|---|---|---|---|
| P01 | Must | OIDC-Login; API-Keys, Scopes, Rotation, Widerruf | FR-006 bis FR-010 | SEC-043, SEC-044, SEC-069 bis SEC-076; DAT-012, DAT-013; API-007, API-045 bis API-047 |
| P02 | Must | Mandanten-/Teamzuordnung aus vertrauenswürdiger Identität | FR-011 bis FR-013 | SEC-010; DAT-004, DAT-022 bis DAT-031; API-051 bis API-053 |
| P03 | Must | Hybride lokale Erkennung, austauschbarer Adapter, DE/EN/FR, CH-Entitäten, Grenzen | FR-014 bis FR-024 | PRV-012 bis PRV-037, PRV-044 bis PRV-073; CON-041, CON-042 |
| P04 | Must | Block, redact, pseudonymize, allow; feste Priorität; Policy-Version | FR-025 bis FR-027 | PRV-001 bis PRV-009, PRV-038, PRV-039, PRV-074 bis PRV-092; DAT-016, DAT-017, DAT-036 |
| P05 | Must | Zwei Adapter (extern, lokal), explizit freigegeben | FR-028 bis FR-030 | PRV-010, PRV-011; SEC-016 bis SEC-020, SEC-037 bis SEC-039; DAT-014, DAT-015; API-037, API-038, API-048, API-049 |
| P06 | Must | Sichere Text-API und Webchat; keine Tools, kein Streaming | FR-004, FR-031 bis FR-034 | API-001 bis API-030, API-057 bis API-072; CON-033; Teil B (§07) |
| P07 | Must | Ergebnisfilter; keine automatische Reidentifikation | FR-035, FR-036 | PRV-043, PRV-089, PRV-093 bis PRV-101 |
| P08 | Must | Metadaten-Audit, Nutzungsübersicht, Rate-/Budgetlimits, Policy-Historie | FR-037 bis FR-041 | SEC-049 bis SEC-054, SEC-083 bis SEC-090; DAT-018 bis DAT-020, DAT-032, DAT-040, DAT-041; API-040, API-043, API-044, API-064 |
| P09 | Must | CH-Hosting als Ziel; optional isoliertes Single-Tenant ohne Telemetrie | FR-042, FR-043 | SEC-005, SEC-011, SEC-014; PRV-018, PRV-022; Teil B (§08) |
| P10 | Should | Dry-run, Policy-Vergleich, CSV-Metadatenexport | FR-044 bis FR-046 | PRV-082; API-031 bis API-036 |
| P11 | Later | Dokumente/OCR, reversible Mappings, SAML/SCIM, MCP, weitere Provider | FR-047 bis FR-051 | Ausschluss im MVP: CON-032, CON-033, FR-036 |

## 9. Datenklassen und Standardaktionen als prüfbare Regeln

Geltungsbereich: externe Route (Master v0.2 §03 Datenklassen). Jede Regel gilt als erfüllt, wenn das genannte Fixture mit ausschliesslich synthetischen Daten das erwartete Ergebnis am Fake Provider und im Audit zeigt.

| Regel | Klasse | Beispiele laut Spec | Standardaktion | Prüfbare Regel (Wenn / Dann) | Anforderung | Verifikation |
|---|---|---|---|---|---|---|
| DK-1 | SECRET | API-Token, Passwörter, private Schlüssel | BLOCK | Wenn mindestens ein validierter SECRET-Treffer vorliegt, dann Entscheid BLOCK, Antwort 403 POLICY_BLOCKED, 0 Provideraufrufe, Audit mit `category_counts.SECRET >= 1`. | PRV-002 | T01 |
| DK-2 | HIGH_RISK | Gesundheit, Sozialhilfe, biometrische Daten zur eindeutigen Identifikation, Strafdaten; interne Hochrisikokategorien | BLOCK | Wenn ein HIGH_RISK-Treffer oder ein entsprechendes Risikosignal vorliegt, dann BLOCK und 0 Provideraufrufe. | PRV-003 | T01 |
| DK-3 | CH_ID | AHV-Nummer, andere behördliche Identifikatoren | BLOCK | Wenn eine AHV13 mit gültiger Prüfziffer erkannt wird, dann BLOCK und 0 Provideraufrufe; ungültige, aber ähnliche Werte werden nicht automatisch freigegeben (PRV-062). | PRV-004 | T01, T02 |
| DK-4 | FINANCIAL | IBAN, Karten, Kontonummern | REDACT | Wenn eine IBAN (MOD-97) oder Kartennummer (Luhn) erkannt wird und keine stärkere Aktion greift, dann wird der Span durch `[REDACTED]` ersetzt und das Original erreicht den Provider nicht. | PRV-005 | T01 |
| DK-5 | CONTACT | E-Mail, Telefon, Adresse | PSEUDONYMIZE | Wenn ein CONTACT-Treffer vorliegt und keine stärkere Aktion greift, dann wird der Span durch einen requestlokalen Platzhalter (z. B. `[EMAIL_1]`) ersetzt; gleiche Entität erhält denselben Platzhalter. | PRV-006 | T01 |
| DK-6 | PERSON | Personenname | PSEUDONYMIZE | Wenn ein PERSON-Treffer vorliegt und keine stärkere Aktion greift, dann wird der Span durch `[PERSON_n]` ersetzt. | PRV-007 | T01 |
| DK-7 | CONFIDENTIAL | interne Projektcodes, Geschäftsgeheimnisse, kundenspezifische Muster | BLOCK bei Treffer | Wenn ein konfiguriertes Muster oder ein Modelltreffer CONFIDENTIAL vorliegt, dann BLOCK und 0 Provideraufrufe. | PRV-008 | T01 |
| DK-8 | UNKNOWN | unklassifizierter Inhalt | nur für freigegebene Low-Risk-Anwendungsfälle nach Policy; sonst BLOCK | Wenn Inhalt als UNKNOWN gilt und für Route/Anwendungsfall keine Low-Risk-Freigabe besteht, dann BLOCK; mit Freigabe Weiterverarbeitung gemäss Policy. | PRV-009 | T01, T17 |

Übergreifende Regeln zur Tabelle:

1. Treffen mehrere Klassen zu, gilt die ranghöchste Aktion gemäss BLOCK > REDACT > PSEUDONYMIZE > ALLOW (PRV-076); Überlappungen werden deterministisch gelöst (PRV-072).
2. Tenant-Policies dürfen die Tabelle verschärfen, das Plattform-Minimum aber nicht abschwächen (PRV-077).
3. Die lokale Route übernimmt die Tabelle nicht automatisch und ist keine pauschale Ausnahme; sie benötigt eine eigene freigegebene Policy (PRV-010).
4. Die Tabelle gilt sinngemäss für die Prüfung der Modellantwort (PRV-043, PRV-095).
5. Offene Punkte zu DK-2, DK-3, DK-4, DK-7 und DK-8: siehe GAP-RA-01, GAP-RA-02, GAP-RA-18 und GAP-RA-21.

## 10. Nicht testbar formulierte oder mehrdeutige Aussagen (Input für die Gap-Analyse)

Die Kennungen `GAP-RA-nn` sind Kandidaten aus diesem Track; die endgültigen `GAP-`IDs vergibt die Gap-Analyse.

### 10.1 Mehrdeutige oder unterbestimmte Aussagen

| Kandidat | Spec-Stelle | Befund | Betroffene Anforderungen | Schwere |
|---|---|---|---|---|
| GAP-RA-01 | §03 DK; §03 Pol; §03 Port | Drei Begriffswelten ohne Zuordnung: Datenklassen (CH_ID, FINANCIAL, CONTACT), Policy-Entitäten (CH_AHV, IBAN, EMAIL) und Typen im Modellresultat (PERSON). | PRV-001, PRV-074 | hoch |
| GAP-RA-02 | §03 DK; §03 Strat; §03 Pol | «Unklassifizierter Inhalt», «Low-Risk-Anwendungsfall» und «Low-Risk-Workflow» sind nicht definiert und nicht modelliert. Wörtlich gelesen wäre jeder Text ohne Treffer zu sperren. | PRV-009, PRV-039 | kritisch |
| GAP-RA-03 | §03 Pol | Inhalt des «Plattform-Minimums» fehlt; Speicherort und Versionierung sind offen (die Tabelle `policies` ist tenantgebunden). | PRV-077 | hoch |
| GAP-RA-04 | §03 Pol; §04 Rollen; §06 CP | «Lockerung» und «produktiv» sind nicht definiert; damit ist das Vier-Augen-Prinzip nicht prüfbar. | PRV-080, API-042, SEC-063 | hoch |
| GAP-RA-05 | §03 Port; §03 Det; §03 Pol | Policy-Schwellen (0.35 bis 0.50) stehen neben «Modellkonfidenz ist keine Freigabebedingung». Quelle der Konfidenz, Verhalten unter der Schwelle und Aktion für heuristische Treffer sind offen. | PRV-033, PRV-062, PRV-073, PRV-075 | hoch |
| GAP-RA-06 | §03 Strat; §06 DP; §02 LC2 | Classifier-Limits müssen den gesamten Text abdecken, die API erlaubt 64 KiB und 30 Nachrichten. Chunking ist nicht geregelt, das Eingabe-Tokenlimit nicht beziffert. | PRV-047, API-023 | hoch |
| GAP-RA-07 | §03 Trans; §06 DP; §01 P07 | Platzhalter gelten pro Request, der Verlauf wird jedes Mal neu geprüft. Platzhalter aus früheren Antworten im Verlauf würden als «nutzereigene Platzhalter» neutralisiert; stabile Nummerierung über mehrere Runden ist nicht geregelt. | PRV-086 bis PRV-088, FR-036 | hoch |
| GAP-RA-08 | §06 Err; §03 FC; §04 Audit | Fehlercodes fehlen oder sind doppeldeutig für: unbekannte Sprache, Überlänge/Trunkierung, Auditstart nicht verfügbar, Sperre nach Versand, Budget erschöpft, If-Match-Konflikt; 403 trägt zwei Codes. | API-055, API-061, PRV-101 | hoch |
| GAP-RA-09 | §06 DP | Wertebereich von `X-Privacy-Decision` fehlt (auch bei gemischten Aktionen); Orakelrisiko nicht bewertet. | API-026 | mittel |
| GAP-RA-10 | §06 DP; §06 CP; §02 Arch | Uneinheitliches Pfadschema (`/v1/...` und `/api/v1/...`); die Preview steht unter «Data Plane» mit Control-Plane-Präfix. | SEC-013 | mittel |
| GAP-RA-11 | §06 Allg; §04 SG; §04 Auth | Für die API gilt Bearer-Token, für Sessions CSRF-Schutz und sichere Cookies, Tokens nicht im localStorage. Token-Art und Session-Modell des Webchats sind nicht festgelegt. | API-007, SEC-075 | hoch |
| GAP-RA-12 | §06 CP gegenüber §01 P01/P08, §04 Rollen, §05 DM | Im API-Vertrag fehlen Endpunkte für Tenant-Anlage (Plattformebene), Mitglieder/Teams, Modellrouten, Policy-Detail/Rollback, Limits und Budgets, Deletion Jobs, Key-Liste/-Rotation, Tenant-Auswahl, Supportfreigabe und Lesen von `admin_events`. | PRV-081, SEC-062, DAT-045, API-052 | hoch |
| GAP-RA-13 | §01 P08; §04 SG; §05 DM | Rate- und Budgetlimits ohne Datenmodell, Bezugsgrösse, Währungslogik und Fehlercode; Verhalten bei fehlenden Usage-Werten des Providers offen; Preisgrundlage für `estimated_cost_minor` (Preis je Modell und Token) fehlt. | FR-039, FR-040, DAT-019 | hoch |
| GAP-RA-14 | §04 Rollen; §06 CP; §05 DM | Sechs Rollen und acht Scopes ohne Zuordnungsmatrix; Data-Plane- und Preview-Scopes unbenannt; Wertebereich `memberships.role` fehlt; MFA-Durchsetzung offen; Modell-Allowlist fehlt bei `service_accounts`. | FR-008, SEC-044, SEC-047, SEC-066 | hoch |
| GAP-RA-15 | §01 P02; §05 DM | Teams sind modelliert, aber fachlich nirgends verwendet; `policy_activations.scope_id` ist undefiniert. | FR-012, DAT-017 | mittel |
| GAP-RA-16 | §01 P10; §06 DP; §03 Pol | Verhältnis Dry-run (Should) zu Preview-Endpunkt (im MVP-Vertrag) unklar; «synthetische Testtexte» technisch nicht erzwingbar; Werte von `mode` ausser `enforce` fehlen. | FR-044, API-031 | mittel |
| GAP-RA-17 | §04 Audit; §05 DM | Audit-Allowlist und `request_events` decken sich nicht (Tokens/Kosten, policy_version gegenüber policy_id); Pseudonymisierung von `actor_ref` und Allowlist für `safe_metadata` fehlen. | SEC-083 | mittel |
| GAP-RA-18 | §03 DK; §03 Det; §05 DM | Mandantenspezifische Muster und Wörterbücher: Speicherort, Schutz (die Begriffe sind selbst vertraulich) und Pflege-API fehlen; Spannung zu «keine Textpayloads». | PRV-008, PRV-064, DAT-005 | hoch |
| GAP-RA-19 | §03 Det; §03 Pol | Spracherkennung: Verfahren, Schwelle und Verhalten bei kurzen Texten fehlen; offen, ob Italienisch im MVP als unbekannte Sprache gesperrt wird. | PRV-065, PRV-067 | mittel |
| GAP-RA-20 | §03 Out; §03 Pol | «Blockieren oder redigieren» im Output ohne Entscheidungsregel; Werte von `output_mode` fehlen. | PRV-095 | mittel |
| GAP-RA-21 | §03 DK; §03 Det; §01 P03 | Unbestimmter Erkennungsumfang: «andere behördliche Identifikatoren», «Kontonummern», «interne Hochrisikokategorien», «alternative Schreibweisen», «begrenzte Prüfung auf Verschleierung»; Adressen ohne Regel. | PRV-003 bis PRV-005, PRV-057, PRV-070, FR-022 | mittel |
| GAP-RA-22 | §06 DP | «Serverseitig ausgewählte Systemvorlage»: Verwaltung, Prüfung und Datenmodell fehlen. | API-012 | mittel |
| GAP-RA-23 | §02 LC5; §02 LC6; §01 P05 | «Unabhängig erneut prüfen», «sensible Kontexte» und «Providervertrag aktiv prüfen» sind technisch nicht bestimmt; Freigabeprozess und -rolle für Routen fehlen. | PRV-041, SEC-019, FR-030 | mittel |
| GAP-RA-24 | §05 DM; §05 TE; §05 Ret; §04 Rollen | Datenmodell-Lücken: Semantik `data_class_limit`, ein einziges `retention_days`, Legal Hold, Rechnungsdaten, Supportfreigaben, «Auth-Service» für globale Identitäten. | DAT-007, DAT-015, DAT-024, DAT-042, DAT-047, SEC-067 | mittel |
| GAP-RA-25 | §01 P09; §02 Arch | «Optional» bei Priorität Must (Single-Tenant), «als Ziel» (CH-Hosting) und «optional dedizierte Datenebene» lassen den Lieferumfang des MVP offen. | FR-042, FR-043, SEC-014 | mittel |
| GAP-RA-26 | §04 SG; §04 Auth | Kontrollen ohne Parameter: «kurzlebige Credentials», «mTLS/Netzwerkisolation nach Deployment», «Integritätscheck». | SEC-040, SEC-050, SEC-081 | mittel |
| GAP-RA-27 | §03 Port | `ClassificationContext`, `DetectionResult` sowie Wertebereiche von `status` und `risk_flags` sind nicht definiert. | PRV-014, PRV-025 | mittel |
| GAP-RA-28 | §01 Komm | BYOK und «faire Nutzungsgrenzen» sind nicht spezifiziert; «falsch positive Entscheidungen» sind ohne Rohtextspeicher nicht automatisch messbar. | CON-036, FR-053 | niedrig |
| GAP-RA-29 | §01 P01; §04 Auth; §04 SG | Ablauf der Key-Rotation (Überlappung), Pepper-Rotation und «sofortiger» Widerruf bei Caches sind nicht beschrieben. | FR-009, SEC-041, SEC-073 | mittel |
| GAP-RA-30 | K-Auftrag; §01 NZ; §01 Disc; §03 DK; §06 CP | Begriffsunschärfen: «eigenständig», «verdeckte» Überwachung, «möglichst» beim Pilotziel, «grundsätzlich ausgeschlossen», «immutable draft». | CON-001, CON-021, CON-027, CON-034, API-041 | niedrig |
| GAP-RA-31 | §06 Allg; §06 DP | «Unbekannte Felder und Parameter ablehnen» ohne Positivliste: Die Spec zeigt nur `model`, `messages`, `max_tokens` und `stream`. Offen ist, ob gängige Parameter wie `temperature`, `top_p` oder `stop` zulässig sind und welche Standardwerte bei fehlendem `stream` oder `max_tokens` gelten. | API-005, API-014, API-019 | mittel |
| GAP-RA-32 | §06 DP; §03 Out | Der Umgang mit Providerantworten, deren `finish_reason` nicht `stop` ist (z. B. wegen `max_tokens` abgeschnitten), mit leerem Inhalt oder mit mehreren `choices` ist nicht geregelt; der Bezug der Antwort-`id` zur `request_id` ist offen. | API-024, PRV-093 | mittel |
| GAP-RA-33 | §04 Audit; §05 DM; §02 LC1 | Der Audit-Umfang für Requests, die vor der Policy-Prüfung abgelehnt werden (400, 401, 413, 429), ist nicht geregelt; ohne verifizierten Tenant kann kein `request_events`-Eintrag entstehen, weil `tenant_id` Pflicht ist. | FR-037, DAT-018 | mittel |

### 10.2 Nicht testbar formulierte Aussagen

| Nr. | Spec-Stelle | Aussage | Warum nicht testbar | Behandlung in diesem Katalog |
|---|---|---|---|---|
| N-01 | §01 Pos | «reduziert den Integrationsaufwand» | keine Messgrösse, kein Vergleichswert | nicht als Anforderung geführt |
| N-02 | §01 Pers | «möglichst wenig Reibung» | kein Kriterium | Hinweis bei FR-054; UX in Teil B |
| N-03 | §01 Pers | «klare Fehler» | kein Kriterium | operationalisiert über API-057 |
| N-04 | K-LP6; §01 P06 | «sichere» Text-API, «sicherer» Webchat | Sammelbegriff | Summe der SEC-/API-Anforderungen (FR-031) |
| N-05 | §01 P09 | «CH-Hosting als Ziel» | Zielformulierung ohne Verbindlichkeit | FR-042, GAP-RA-25 |
| N-06 | §01 P03 | «dokumentierte Grenzen» | Umfang und Tiefe offen | FR-024 |
| N-07 | §01 Komm | «faire Nutzungsgrenzen» | kein Massstab | GAP-RA-28 |
| N-08 | K-LP1; §03 Cls | «kleines» lokales KI-Modell | keine Grössengrenze | indirekt über PRV-053 |
| N-09 | §03 DK | «Freitext über sensible Umstände kann auch ohne Namen personenbezogen sein» | Feststellung ohne Handlungsvorgabe | Risikohinweis; Erkennung über PRV-035 |
| N-10 | §03 Strat | «Ein syntaktisch korrektes Ergebnis ohne Treffer beweist keine Anonymität» | Feststellung | als Claim-Verbot gefasst (PRV-049) |
| N-11 | §02 LC8; §02 TB | keine Garantie für RAM-Zeroing; kompromittierter Host | Grenzen, keine Kontrollen | als Dokumentationspflicht gefasst (SEC-026, SEC-030) |
| N-12 | §02 Arch | «Erst bei gemessenem Bedarf aufteilen» | Messgrösse und Schwelle fehlen | CON-038 |
| N-13 | §04 Auth | «Least Privilege» | ohne Geltungsbereich | SEC-079 |
| N-14 | §04 IR | «unverzüglich informieren gemäss Vertrag/Anwendbarkeit» | Frist fehlt | SEC-093; Teil B (§09) |
| N-15 | §03 Det | «Konfidenz pro Kategorie kalibrieren» | Verfahren und Zielwert fehlen | PRV-073, GAP-RA-05 |
| N-16 | §03 Det | «stabiler Tie-Breaker» | Regel fehlt | PRV-072 |
| N-17 | §04 Grenzen | «OWASP-Risiken werden nur teilweise abgedeckt» | welche Risiken, ist offen | SEC-096 |
| N-18 | §04 SG; §06 Err | Zeit-/Concurrencylimits, Circuit Breaker, «begrenzte Wiederholung» | Parameter fehlen | SEC-051, SEC-052, SEC-054, API-070 |
| N-19 | K-Auftrag; §01 Pos | Entscheidungen «nachvollziehbar» | kein Kriterium | operationalisiert über FR-003 und SEC-083 |
| N-20 | K-Auftrag | Schweizer KMU als «initialer Zielmarkt» | nicht technisch | CON-004 |

## 11. Vollständigkeits-Selbstcheck

Die Zahlen wurden maschinell aus den Tabellen dieses Dokuments ermittelt (Zählung der Spalte Quelle). Eine Anforderung mit mehreren Quellen zählt in jedem genannten Abschnitt.

### 11.1 Umfang

| Präfix | Anzahl | Must | Should | Later | davon `unklar -> GAP` |
|---|---|---|---|---|---|
| CON- | 46 | 39 | 7 | 0 | 5 |
| FR- | 54 | 44 | 5 | 5 | 12 |
| PRV- | 102 | 99 | 2 | 1 | 27 |
| SEC- | 98 | 97 | 1 | 0 | 13 |
| DAT- | 49 | 48 | 1 | 0 | 8 |
| API- | 72 | 71 | 1 | 0 | 11 |
| **Total** | **421** | 398 | 17 | 6 | 76 |

| Release (Vorschlag) | R0.1 | R0.2 | R0.3 | R0.4 | R0.5 | R1.0 | Später |
|---|---|---|---|---|---|---|---|
| Anzahl Anforderungen | 112 | 104 | 122 | 28 | 32 | 17 | 6 |

### 11.2 Abdeckung Spec-Abschnitt -> Anforderungen

| Spec-Abschnitt (Master v0.2) | Anzahl | Verteilung nach Präfix | Detail |
|---|---|---|---|
| Kopfteil: Auftrag | 7 | CON 4, FR 3 | – |
| Kopfteil: Verwendung dieser Master-Datei | 1 | CON 1 | – |
| Kopfteil: Änderung zur Version 0.1 | 8 | FR 4, PRV 3, SEC 1 | – |
| Kopfteil: Verbindliche Leitplanken | 28 | CON 9, FR 2, PRV 6, SEC 10, DAT 1 | LP1: 4, LP2: 6, LP3: 2, LP4: 6, LP5: 2, LP6: 6, LP7: 2 |
| Kopfteil: Entscheidungen des Auftraggebers | 5 | CON 5 | – |
| §01 Problem und Positionierung | 5 | CON 1, FR 4 | – |
| §01 Zielkunden und Personas | 9 | CON 1, FR 6, API 2 | – |
| §01 Discovery vor Implementierung | 8 | CON 8 | – |
| §01 Anforderungen (P01 bis P11) | 49 | CON 2, FR 47 | P01: 5, P02: 3, P03: 11, P04: 3, P05: 3, P06: 5, P07: 2, P08: 5, P09: 2, P10: 3, P11: 7 |
| §01 Nicht-Ziele | 8 | CON 7, API 1 | – |
| §01 Kommerzielle Hypothese | 5 | CON 3, FR 2 | – |
| §02 Architekturentscheidung | 6 | CON 2, SEC 4 | – |
| §02 Stack-Vorschlag | 18 | CON 5, PRV 4, SEC 7, DAT 2 | – |
| §02 Request Lifecycle | 36 | FR 2, PRV 15, SEC 14, API 5 | Schritt 1: 5, Schritt 2: 5, Schritt 3: 1, Schritt 4: 7, Schritt 5: 3, Schritt 6: 5, Schritt 7: 6, Schritt 8: 4 |
| §02 Trust Boundaries | 5 | CON 1, SEC 4 | – |
| §02 ADRs (vor Build) | 3 | CON 3 | – |
| §03 Datenklassen und Standardregeln | 12 | CON 1, PRV 11 | – |
| §03 Lokaler KI-Classifier (Einleitung) | 6 | CON 4, PRV 2 | – |
| §03 Detector-Port und Modellresultat | 20 | PRV 20 | – |
| §03 Verarbeitungsstrategie | 16 | PRV 16 | – |
| §03 Modellvergleich vor Pilot | 5 | PRV 5 | – |
| §03 Detektion | 21 | FR 1, PRV 20 | – |
| §03 Policy-Format | 11 | PRV 11 | – |
| §03 Transformation | 8 | FR 1, PRV 7 | – |
| §03 Output | 7 | PRV 7 | – |
| §03 Fail closed | 9 | PRV 8, SEC 1 | – |
| §04 Schutzgüter und Risikotabelle | 43 | PRV 4, SEC 35, DAT 3, API 1 | – |
| §04 Rollen und Rechte | 9 | PRV 1, SEC 8 | – |
| §04 Auth und Schlüssel | 14 | FR 1, SEC 13 | – |
| §04 Audit und Fehler | 7 | SEC 7 | – |
| §04 Incident Response | 5 | SEC 5 | – |
| §04 Grenzen | 4 | CON 2, SEC 2 | – |
| §05 Einleitung und Tabellenentwurf | 21 | DAT 21 | – |
| §05 Tenant Enforcement | 17 | DAT 17 | – |
| §05 Retention | 15 | PRV 1, SEC 4, DAT 10 | – |
| §06 Einleitung | 9 | SEC 1, API 8 | – |
| §06 Data Plane | 32 | PRV 1, SEC 1, API 30 | – |
| §06 Control Plane | 19 | SEC 1, API 18 | – |
| §06 Fehlervertrag | 18 | PRV 1, SEC 1, API 16 | – |

### 11.3 Prüfpunkte

| Prüfpunkt | Ergebnis |
|---|---|
| Jeder Abschnitt des Kopfteils und der Kapitel 01 bis 06 ist mit mindestens einer Anforderung vertreten | erfüllt (Tabelle 11.2, kein Abschnitt mit 0) |
| Jede Leitplanke (1 bis 7), jeder Lifecycle-Schritt (1 bis 8) und jede P-Zeile (P01 bis P11) ist vertreten | erfüllt (Spalte Detail) |
| IDs eindeutig und je Präfix lückenlos dreistellig nummeriert | erfüllt (Skriptprüfung) |
| Jede Zeile hat acht Spalten und eine Formulierung mit «muss» oder «darf» | erfüllt (Skriptprüfung) |
| Alle Tests T01 bis T20 sind mindestens einer Anforderung zugeordnet | erfüllt |
| Alle referenzierten Anforderungs-IDs existieren | erfüllt (Skriptprüfung) |
| Jede Markierung `unklar -> GAP` ist einem Kandidaten in 10.1 zugeordnet | erfüllt (manuell geprüft) |
| Nicht abgedeckt (bewusst): Kapitel 07 bis 12 | Teil B (Track re-b) |
| Mermaid-Kontextdiagramm (1.4) syntaktisch gültig | erfüllt (Parser der Mermaid-Bibliothek 11.17.2; Darstellung auf GitHub nicht geprüft) |
| Nicht verifiziert | Eignung und Lizenz der Modellartefakte (A-04) nur auf Registry-/Model-Card-Ebene geprüft |

## 12. Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Frage | Optionen | Empfehlung |
|---|---|---|---|
| E-01 | Was bedeutet UNKNOWN bzw. «freigegebener Low-Risk-Anwendungsfall» (GAP-RA-02)? | (a) UNKNOWN = unvollständig oder unsicher klassifiziert, immer BLOCK; trefferloser Text passiert nur auf Routen/Anwendungsfällen mit ausdrücklicher Low-Risk-Freigabe. (b) Trefferloser Text ist auf jeder freigegebenen Route erlaubt. (c) Wörtlich: alles Unklassifizierte sperren. | (a); als ADR festhalten und Freigabe im Datenmodell abbilden |
| E-02 | Wie hängen Datenklassen und Entitätstypen zusammen (GAP-RA-01)? | (a) Zweistufig: Klasse als Oberbegriff, Entitätstypen fest zugeordnet. (b) Nur Klassen. (c) Nur Entitätstypen. | (a); Plattform-Minimum auf Klassenebene, Tenant-Regeln auf beiden Ebenen |
| E-03 | Was ist das Plattform-Minimum und was gilt als Lockerung (GAP-RA-03, GAP-RA-04)? | (a) Minimum = Standardtabelle aus §03 für SECRET, HIGH_RISK und CH_ID; Lockerung = jede Änderung, die für mindestens eine Kategorie eine rangniedrigere Aktion, eine höhere Schwelle, eine zusätzliche Sprache/Route oder eine Low-Risk-Freigabe bewirkt. (b) Minimum = gesamte Standardtabelle. | (a) als Startpunkt, Bestätigung durch Auftraggeber und Privacy Owner |
| E-04 | Wie verhalten sich Platzhalter in mehrstufigen Dialogen (GAP-RA-07)? | (a) Deterministische Nummerierung nach erstem Vorkommen über den gesamten Verlauf; Platzhalter in Assistant-Nachrichten, die zum Mapping des Requests passen, gelten als bekannt. (b) Webchat im MVP nur einstufig. (c) Clientseitige Rückersetzung als spätere Ausbaustufe. | (a), abgesichert durch einen Spike; (b) als Rückfallposition |
| E-05 | Gehört die Preview zum MVP (GAP-RA-16)? | (a) Must im MVP. (b) Should gemäss P10. | (b) formal, Umsetzung in R0.4 einplanen, weil sie die Policy-Arbeit prüfbar macht |
| E-06 | Welche Fehlercodes gelten für Fail-closed-Fälle (GAP-RA-08)? | (a) Inhaltsbedingt = 403 POLICY_BLOCKED, technisch nicht prüfbar = 503 PRIVACY_UNAVAILABLE, plus neue Codes für Sperre nach Versand, Budget und Versionskonflikt. (b) Keine neuen Codes. | (a); Ergänzung im OpenAPI-Review beschliessen |
| E-07 | Wie authentisiert sich der Webchat (GAP-RA-11)? | (a) Serverseitige Session mit HttpOnly-Cookie und CSRF-Schutz (BFF-Muster, Charter H5); Bearer-Token nur für Servicekonten. (b) Token im Browser-Speicher (nur RAM) mit Bearer. | (a); per ADR entscheiden |
| E-08 | Wie werden Texte geprüft, die das Kontextfenster des Classifiers überschreiten (GAP-RA-06)? | (a) Chunking mit Überlappung und Nachweis vollständiger Abdeckung. (b) API-Limits auf das Classifier-Limit senken. (c) Sperren. | Entscheid nach dem Local-AI-Spike; bis dahin (c) als Standard |
| E-09 | Worauf wirken Policy-Schwellen (GAP-RA-05)? | (a) Nur auf Regel- und Heuristik-Scores; Modelltreffer zählen ohne Schwelle; unter der Schwelle gilt die Aktion `uncertain`. (b) Auch auf Modellkonfidenz. | (a), weil (b) der Vorgabe «Modellkonfidenz ist keine Freigabebedingung» widerspricht |
| E-10 | Rollen-Scope-Matrix, fehlende Endpunkte und Positivliste der Request-Parameter (GAP-RA-12, GAP-RA-14, GAP-RA-31) | (a) Vor R0.1 im OpenAPI-Entwurf ergänzen und abnehmen. (b) Schrittweise je Release. | (a) |
| E-11 | Werden italienische Texte im MVP gesperrt (GAP-RA-19)? | (a) Sperren als nicht unterstützte Sprache. (b) Zulassen mit eingeschränkter Erkennung. | (a) gemäss Fail-closed; in der Dokumentation ausweisen |
| E-12 | Offene Entscheidungen aus dem Kopfteil: Budget, Teamgrösse, Hosting-Anbieter, Identitätsprovider, Pilotkunden, Vertrags- und Preisgestaltung | Optionen und Bewertungen: internes Dokument, nicht im Repo | vor Phase-Gate bestätigen (CON-010) |
| E-13 | Gilt für Provideradapter die Priorität der Spec (zwei Adapter im MVP, weitere Provider `Later`) oder das später ergänzte Mehranbieter-Ziel (A-09)? | (a) Spec-Stand beibehalten: Das interne Anfrage-/Antwortmodell wird von Beginn an anbieterneutral ausgelegt, weitere Adapter folgen nach dem MVP. (b) Weitere Anbieter-Adapter in den MVP aufnehmen und FR-051 hochstufen. | (a) als Startpunkt, weil jeder zusätzliche Adapter eigene Egress-, Vertrags- und Testnachweise verlangt; Entscheid durch den Auftraggeber, Abweichung von der Spec per ADR dokumentieren |

## 13. Auswirkungen auf das Backlog

Die Tickets der Spec (Master v0.2 §11) bleiben erhalten. Zuordnung der Anforderungen dieses Katalogs und vorgeschlagene Ergänzungen:

| Ticket | Abgedeckte Anforderungen (Teil A) | Ergänzung aus diesem Katalog |
|---|---|---|
| DISC-01 | CON-016 bis CON-022 | Ergebnisse intern führen; im Repo nur neutrale Summary |
| ARCH-01 | CON-006, CON-007, CON-037, CON-038, CON-044, CON-045; SEC-027, SEC-031 | zusätzliche ADR-Kandidaten: Taxonomie, UNKNOWN/Low-Risk, Lockerungsdefinition, Platzhalter im Verlauf, Fehlercodes, Webchat-Authentisierung |
| SEC-01 | SEC-042, SEC-055 bis SEC-060; CON-009, CON-012 | Claim-Wortliste als CI-Check |
| IAM-01 | FR-006 bis FR-013; SEC-043 bis SEC-047, SEC-061 bis SEC-076 | Rollen-Scope-Matrix als Lieferobjekt (GAP-RA-14) |
| DB-01 | DAT-001 bis DAT-038 | Tabellen für Limits/Budgets, Low-Risk-Freigaben, Systemvorlagen, Supportfreigaben, Legal Hold klären (GAP-RA-13, GAP-RA-24) |
| API-01 | API-001 bis API-030, API-057 bis API-072; PRV-102 | fehlende Endpunkte und Fehlercodes im OpenAPI-Entwurf ergänzen (GAP-RA-08, GAP-RA-12, GAP-RA-31) |
| PRIV-01 | FR-014 bis FR-024; PRV-012 bis PRV-037, PRV-044 bis PRV-073 | Spikes: Span-Auflösung, Chunking, Spracherkennung (GAP-RA-06, GAP-RA-19) |
| POL-01 | FR-025 bis FR-027; PRV-001 bis PRV-011, PRV-038, PRV-039, PRV-074 bis PRV-084 | Plattform-Minimum und Lockerungsprüfung als eigene Akzeptanztests |
| PRIV-02 | PRV-040 bis PRV-042, PRV-085 bis PRV-092 | Testfälle für Platzhalter im mehrstufigen Dialog (GAP-RA-07) |
| ROUTE-01 | FR-028 bis FR-030; SEC-016 bis SEC-020, SEC-037 bis SEC-039, SEC-077, SEC-082; DAT-014, DAT-015 | Freigabeprozess für Routen definieren (GAP-RA-23) |
| PRIV-03 | FR-035, FR-036; PRV-043, PRV-093 bis PRV-101 | Entscheidungsregel Block gegenüber Redaction im Output (GAP-RA-20); Umgang mit abgeschnittenen Antworten (GAP-RA-32) |
| AUD-01 | FR-037; SEC-083 bis SEC-090; DAT-018, DAT-020, DAT-032, DAT-040 | Audit-Schema mit Allowlist abgleichen (GAP-RA-17); Audit-Umfang abgelehnter Requests festlegen (GAP-RA-33) |
| COST-01 | FR-038 bis FR-040; SEC-051 bis SEC-054; DAT-019, DAT-049 | Limit-/Budgetmodell spezifizieren (GAP-RA-13) |
| UI-01 | FR-032, FR-054; API-030; PRV-099; SEC-045, SEC-046, SEC-075 | Details in Teil B |
| OPS-01 | SEC-025, SEC-049, SEC-050, SEC-078; DAT-033, DAT-041 bis DAT-047 | Details in Teil B |
| QA-01 | SEC-033, SEC-034, SEC-097; PRV-050 bis PRV-054 | Traceability Anforderung -> Test aus diesem Katalog übernehmen |
| LEG-01 | CON-013, CON-014, CON-023, CON-030; SEC-091, SEC-093 | Details in Teil B |

Vorgeschlagene neue Backlog-Einträge (Grösse S/M/L als Grobschätzung, keine Zusage):

| Vorschlag | Inhalt | Abhängigkeit | Grösse | Release |
|---|---|---|---|---|
| REQ-01 | Glossar und Taxonomie (Datenklasse, Entitätstyp, Entscheid, Lockerung, Low-Risk-Anwendungsfall) | ARCH-01 | S | R0.1 |
| REQ-02 | Traceability-Matrix Anforderung -> Ticket -> Test, maschinenlesbar und in CI geprüft | REQ-01 | M | R0.1 |
| IAM-02 | Rollen-Scope-Matrix inklusive Data-Plane- und Preview-Scopes sowie MFA-Durchsetzung | ARCH-01; Voraussetzung für den Abschluss von IAM-01 | S | R0.1 |
| API-02 | OpenAPI-Ergänzungen: fehlende Control-Plane-Endpunkte, Fehlercodes, Wertebereich `X-Privacy-Decision`, Positivliste der Request-Parameter | API-01 | M | R0.1 |
| POL-02 | Plattform-Minimum, Lockerungserkennung und Low-Risk-Freigabe im Policy-Modell | POL-01 | M | R0.2 |
| PRIV-04 | Platzhalter-Konsistenz im mehrstufigen Dialog (Spike und Tests) | PRIV-02 | M | R0.2 |
| PRIV-05 | Verfahren für lange Eingaben (Chunking oder Limit) und Spracherkennung | PRIV-01 | M | R0.2 |
| COST-02 | Datenmodell und Semantik für Rate- und Budgetlimits | DB-01; Voraussetzung für COST-01 | M | R0.3 |
