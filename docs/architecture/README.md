# Architekturübersicht Gateway AI

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 (Architekturentscheidung, Request Lifecycle, Trust Boundaries, Stack), §03 (Detector-Port, Verarbeitungsstrategie, Fail closed), §04 (Grenzen), §05, §06; Team-Charter §9 und §13 (Demo-Schnitt D1); INV-01 bis INV-42

## 1. Zweck und Lesehilfe

Diese Seite ist der Einstieg in die Zielarchitektur von Gateway AI. Sie zeigt drei Sichten im C4-Stil (Systemkontext, Container, Komponenten der Privacy Engine), stellt Ziel-MVP und Demo-Schnitt D1 gegenüber und verweist auf die Detaildokumente. Neue Architektur wird hier nicht festgelegt. Massgeblich bleiben die Master-Spezifikation v0.2 und die verlinkten Dokumente.

Kennzeichnungen:

| Kennzeichen | Bedeutung |
|---|---|
| [Spec] | direkt aus Master v0.2 |
| [AV] | aus `architekturvalidierung.md` (Vorschlag des Architektur-Tracks, Entscheid per ADR offen) |
| Annahme | nicht durch Spezifikation oder Charter festgelegt, hier gesetzt |
| Änderungsvorschlag (ÄV) | Abweichung von der Spezifikation, mit Begründung; braucht Bestätigung am Phasentor |

Diagramme sind Mermaid-Flowcharts mit Untergruppen. Jede Untergruppe mit dem Präfix «VB» ist ein Vertrauensbereich gemäss Master v0.2 §02 Trust Boundaries: Client, IdP, Gateway, Detector, DB, Secret Store, Provider, Observability. Der Ingress ist zusätzlich als eigener Bereich gezeichnet, wie im Threat Model (Abschnitt 4).

## 2. Leitplanken, die jede Sicht prägen

| Nr. | Leitplanke | Folge für die Architektur | Quelle |
|---|---|---|---|
| L1 | Das lokale Modell klassifiziert nur. | Es entscheidet nicht, transformiert nicht und gibt nichts frei. Die Policy Engine entscheidet deterministisch. Ein Regeltreffer kann vom Modell nie aufgehoben werden. Autorisierung läuft unabhängig vom Modell. | [Spec] Leitplanken, §03; INV-03, INV-25 |
| L2 | Fail closed. | Detector-Timeout, fehlende Policy, unbekannte Sprache, Offsetfehler, Fehler im Output-Filter oder nicht startbares Audit führen zu Sperre. Keine Providerverbindung ohne erfolgreiche Prüfung. Kein Fallback auf eine andere Route oder ein schwächeres Erkennungsprofil. | [Spec] §02 Schritte 3 bis 5, §03 Fail closed; INV-01, INV-02, INV-08 |
| L3 | Keine Rohtexte in Logs. | Keine Rohtexte, Treffertexte oder Prompt-Hashes in Logs, Traces, Metriken, Fehlern, Datenbank oder Caches. Rohtext existiert nur flüchtig im Arbeitsspeicher. | [Spec] Leitplanken, §04 Audit; INV-13, INV-14 |
| L4 | Mandant nur serverseitig. | Tenant und Actor stammen aus der geprüften Identität (Session oder API-Schlüssel), nie aus Client-Headern. Jede Datenbanktransaktion trägt den Mandantenkontext. | [Spec] §01 P02, §05; INV-21, INV-22 |
| L5 | Ehrliche Abdeckung. | Gateway AI schützt nur Verkehr, der über seine API läuft. Die Endkunden-Apps der Anbieter (Web- und Mobile-Chat von ChatGPT, Claude, Gemini) laufen nicht durch das Gateway. Dafür braucht es separate Endpoint-, Netzwerk- oder Organisationskontrollen. | [Spec] §01 Nicht-Ziele, §04 Grenzen; Charter §9 |
| L6 | Keine Vollständigkeitsversprechen. | Die Erkennung ist nicht lückenlos. Pseudonymisierter Text kann personenbezogen bleiben. Der Provider sieht transformierten Text und Verbindungsdaten. | [Spec] Leitplanken, §02 Trust Boundaries |

## 3. Architekturentscheid in Kürze

1. **Modularer Monolith** für API, Control Plane und Privacy Engine; Aufteilung erst bei gemessenem Bedarf (ADR-001). [Spec] §02
2. **Lokaler Inferenzserver** als isolierter Dienst im internen Netz, ohne Egress, ohne Tools, ohne Datenbankzugriff. Klassifizierer und optionaler lokaler Generationsserver sind getrennte Dienste mit getrennter Konfiguration. [Spec] §02, §03, §08
3. **Data Plane und Control Plane getrennt**: über Routen, Berechtigungen und Netzwerkregeln [Spec] §02; geschnitten nach Fähigkeit (Rohtext, Klassifizierer, Provider-Egress gehören zur Data Plane), gleiches Image mit Rollen `data`, `control`, `jobs` und Profilen `split` oder `all-in-one` [AV] 4.4.
4. **Privacy Engine als reine Bibliothek** ohne Netz-, Datenbank- oder Log-Seiteneffekte; Ein- und Ausgänge über Ports. [AV] 6.2, Charter H3
5. **Schmale Provider-Adapter** hinter einem kanonischen Anfrage- und Antwortmodell; neu aufgebaute Allowlist-Payload, feste Endpunkte, kein stiller Wechsel von Anbieter oder Rechtsraum. [Spec] §02 Schritt 6; Charter §9
6. **Stack** [Spec] §02, Charter H1/H5: Python mit FastAPI, Pydantic, SQLAlchemy und Alembic; PostgreSQL mit RLS; React und TypeScript; Ollama als Entwicklungsadapter für die lokale Inferenz. Versionen und Lizenzen: `tech-stack-und-lizenzen.md`; Basisversionen offen (ADR-021).

## 4. Sicht 1: Systemkontext

```mermaid
flowchart LR
    subgraph vbClient["VB Client, nicht vertrauenswürdig"]
        member["Fachmitarbeitende<br/>Webchat im Browser"]
        admin["Administration<br/>Tenant Owner, Policy Admin, Auditor"]
        app["Kunden-App<br/>Servicekonto mit Gateway-API-Schlüssel"]
    end

    subgraph vbIdp["VB IdP"]
        idp["Identity Provider<br/>OIDC"]
    end

    subgraph vbGw["VB Gateway"]
        gw["Gateway AI<br/>Text-API, Webchat, Control Plane,<br/>Privacy Engine"]
    end

    subgraph vbDet["VB Detector, internes Netz ohne Egress"]
        inf["Lokaler Inferenzserver<br/>nur Klassifizierung"]
    end

    subgraph vbProv["VB Provider, Modellziele"]
        oai["OpenAI API"]
        ant["Anthropic API"]
        gem["Google Gemini API"]
        lgen["Lokaler Generationsserver<br/>optional, eigene Policy"]
    end

    consumer["Endkunden-Apps der Anbieter<br/>Web- und Mobile-Chat"]

    member -->|"HTTPS, Session-Cookie"| gw
    admin -->|"HTTPS, Session-Cookie, MFA am IdP"| gw
    app -->|"HTTPS, Bearer Gateway-Token"| gw
    gw -->|"OIDC Code und PKCE, serverseitig"| idp
    gw -->|"Rohtext-Segmente, erlaubte Kategorien"| inf
    gw -->|"nur geprüfter, transformierter Text"| oai
    gw -->|"nur geprüfter, transformierter Text"| ant
    gw -->|"nur geprüfter, transformierter Text"| gem
    gw -->|"gemäss lokaler Policy"| lgen
    member -.->|"direkt, nicht durch das Gateway"| consumer
```

Lesehinweise:

1. Der Inferenzserver für die Klassifizierung gehört zum Lieferumfang, steht aber in einem eigenen Vertrauensbereich: Er erhält Rohtext, hat keinen Egress und kein Provider-Token. [Spec] §03 Detector-Port
2. Die gestrichelte Linie zeigt die Grenze aus L5: Direkte Nutzung der Endkunden-Apps der Anbieter wird nicht erfasst.
3. Weitere Anbieter (Azure OpenAI, AWS Bedrock, Vertex AI, Mistral, Schweizer und EU-Hoster) sind Zielbild nach Charter §9, aber nicht Teil von MVP oder Demo D1.
4. Secret Store und Observability sind in Sicht 2 gezeigt.

## 5. Sicht 2: Container

```mermaid
flowchart TB
    subgraph vbClient["VB Client"]
        spa["Web-UI<br/>React, TypeScript, statisch ausgeliefert<br/>Chatverlauf nur im Browser-RAM"]
        app["Kunden-App"]
    end

    subgraph vbIngress["VB Ingress"]
        ingress["Ingress<br/>TLS, Bodylimit 64 KiB,<br/>keine Body-Logs"]
    end

    subgraph vbGw["VB Gateway, modularer Monolith, ein Image"]
        dp["Data Plane, Rolle data<br/>Chat-API, Models, Preview,<br/>Privacy Engine, Provider-Router"]
        cp["Control Plane, Rolle control<br/>Admin-API, Login über BFF, Sessions"]
        jobs["Jobs, Rolle jobs<br/>Reconciler, Retention, Löschaufträge"]
        eproxy["Egress-Kontrolle<br/>Host- und Port-Allowlist"]
    end

    subgraph vbDet["VB Detector, kein Egress"]
        inf["Inferenzserver<br/>gepinntes Klassifizierungsmodell"]
    end

    subgraph vbDb["VB DB"]
        pg[("PostgreSQL mit RLS<br/>nur Metadaten")]
        ctr[("Zähler-Store<br/>MVP in PostgreSQL, optional Valkey")]
    end

    subgraph vbSec["VB Secret Store"]
        sec[("Secret Store und KMS<br/>Anbieter-Schlüssel")]
    end

    subgraph vbIdp["VB IdP"]
        idp["Identity Provider"]
    end

    subgraph vbProv["VB Provider"]
        prov["Anbieter-APIs<br/>OpenAI, Anthropic, Gemini"]
        lgen["Lokaler Generationsserver<br/>optional, eigene Policy"]
    end

    subgraph vbObs["VB Observability"]
        obs["Metriken und Traces<br/>nur Allowlist-Metadaten"]
    end

    spa --> ingress
    app --> ingress
    ingress -->|"/v1, Chat des BFF, Preview"| dp
    ingress -->|"/api/v1, Login"| cp
    dp -->|"Rohtext-Segmente, internes Netz"| inf
    dp -->|"Snapshot lesen, Audit anfügen"| pg
    dp -->|"Zähler, keine Texte"| ctr
    dp -->|"Schlüssel lesen"| sec
    dp -->|"ApprovedEgressPayload"| eproxy
    eproxy --> prov
    dp -->|"getrennte private Route, lokale Policy"| lgen
    cp -->|"Policy-Versionen schreiben, Audit lesen"| pg
    cp -->|"Schlüssel nur schreiben"| sec
    cp -->|"OIDC"| idp
    jobs -->|"Retention, Abgleich"| pg
    dp -->|"Push, Allowlist"| obs
    cp -->|"Push, Allowlist"| obs
```

| Container | Aufgabe | Rohtext im Speicher | Quelle |
|---|---|---|---|
| Web-UI | Webchat und Administration, statisch ausgeliefert; Tokens bleiben serverseitig (BFF) | ja, nur im Browser-RAM | [Spec] §07; [AV] ADR-009 |
| Ingress | TLS-Terminierung, Bodylimit, Rate-Limit vor Authentisierung | ja, im Durchgang | [Spec] §02 Schritt 1, §08 Baseline |
| Data Plane | Lifecycle L1 bis L12, Privacy Engine, Provider-Router | ja, flüchtig | [AV] 4.4, 5.1 |
| Control Plane | Policies, Schlüssel, Anbieter, Audit-Abfrage, Login | nein | [Spec] §06 Control Plane |
| Jobs | Reconciler, Retention, Löschaufträge | nein | [AV] 4.2 |
| Egress-Kontrolle | nur freigegebene Hosts und Ports, keine Redirects | nein, nur transformierter Text | [Spec] §02 Schritt 6, §04 SSRF |
| Inferenzserver | Klassifizierung, gepinntes Modell, keine Prompt-Logs, keine persistenten Caches | ja, flüchtig | [Spec] §03, §08 |
| PostgreSQL | Konfiguration, Policy-Versionen, Audit-Metadaten | nein | [Spec] §05 |
| Zähler-Store | Rate-Limits, Quoten, Budgets; nur Tenant-/Actor-IDs und Zählwerte | nein | [Spec] §02 Stack; [AV] TB-11, ADR-012 |
| Lokaler Generationsserver | optionale Modellroute mit eigener Policy, gleicher Lifecycle inkl. Audit | ja, gemäss lokaler Policy | [Spec] §02, §03; [AV] TB-05 |
| Secret Store | Anbieter-Schlüssel; Data Plane liest, Control Plane schreibt nur | nein | [Spec] §04 Auth und Schlüssel |

Zwischen Data Plane und Control Plane gibt es keine direkten Aufrufe. Die Kopplung läuft über versionierte Konfiguration in der Datenbank. [AV] 4.2

## 6. Sicht 3: Komponenten der Privacy Engine

```mermaid
flowchart TB
    segs["Textsegmente aus der Data Plane<br/>nach Schema- und Limitprüfung"]
    snap["PolicySnapshot<br/>Policy-Version, Classifier-Profil"]

    subgraph vbGwCore["VB Gateway: Privacy Engine, reiner Kern ohne I/O"]
        norm["Normalizer<br/>NFKC-Analyseansicht, Offset-Mapping,<br/>Zero-Width-Erkennung"]
        rules["Rule Scanner<br/>AHV, IBAN, Karten, E-Mail, Telefon,<br/>Secrets, eigene Begriffe"]
        port["Port LocalClassifier"]
        contract["Classifier-Vertrag<br/>Schema- und Span-Validierung"]
        merge["Vereinigung<br/>Regeltreffer bleiben erhalten,<br/>Überlappungen deterministisch"]
        policy["Policy Engine<br/>BLOCK vor REDACT vor<br/>PSEUDONYMIZE vor ALLOW"]
        trans["Transformer<br/>Platzhalter je Anfrage, REDACTED"]
        recheck["Egress-Recheck<br/>erzeugt ApprovedEgressPayload"]
        outf["Output-Filter<br/>erzeugt ReleasableResponse"]
    end

    subgraph vbGwAdapter["VB Gateway: Adapter mit I/O"]
        infad["Inferenz-Adapter<br/>Ollama oder OpenAI-kompatibel"]
        router["Provider-Router und Adapter"]
    end

    subgraph vbDet["VB Detector"]
        inf["Lokaler Inferenzserver<br/>klassifiziert nur"]
    end

    block["Sperre oder Fehler<br/>kein Egress, keine Antwort"]

    segs --> norm
    norm --> rules
    norm --> port
    port -->|"Aufruf über Port"| infad
    infad -->|"internes Netz"| inf
    infad -->|"Rohresultat"| contract
    rules --> merge
    contract --> merge
    merge --> policy
    snap --> policy
    policy -->|"kein BLOCK"| trans
    trans --> recheck
    recheck -->|"ApprovedEgressPayload"| router
    router -->|"gepufferte Antwort"| outf
    norm -->|"Mapping-Fehler"| block
    contract -->|"ungültig, Timeout, unvollständig"| block
    policy -->|"BLOCK"| block
    recheck -->|"Resttreffer"| block
    outf -.->|"Antwort erneut analysieren"| norm
    outf -->|"nicht freigebbar"| block
```

| Komponente | Aufgabe | Sperrt bei | Quelle |
|---|---|---|---|
| Normalizer | Analyseansicht mit Offset-Mapping; das Original wird anhand validierter Spans transformiert | Mappingfehler, nicht analysierbare Kodierung | [Spec] §03 Detektion |
| Rule Scanner | strukturierte Kennzeichen mit Prüfziffern (AHV EAN-13, IBAN MOD-97, Luhn), Secrets, eigene Begriffe | – (Treffer gehen immer in die Vereinigung) | [Spec] §03 Verarbeitungsstrategie 1 |
| Port LocalClassifier | interner Vertrag zum Modell; nur normalisierte Texte und erlaubte Kategorien | – | [Spec] §03 Detector-Port; [AV] 6.2 |
| Classifier-Vertrag | strikte Prüfung des Rohresultats (Schema, Typen, Spans oder Zitate) | Timeout, OOM, Schemafehler, Trunkierung, nicht eindeutig zuordenbar | [Spec] §03; `ausgabeschema-und-validierung.md` |
| Vereinigung | Kandidaten vereinigen; stärkste Aktion, dann längster Span, stabiler Tie-Breaker | – | [Spec] §03 Detektion |
| Policy Engine | deterministischer Entscheid je Datenklasse aus genau einer Policy-Version | fehlende Policy, unbekannte Sprache, UNKNOWN ausserhalb freigegebener Low-Risk-Fälle | [Spec] §03 Datenklassen, Policy-Format |
| Transformer | Platzhalter `[PERSON_1]` je Anfrage, gleiche Entität gleicher Platzhalter, `[REDACTED]` | Kollision mit nutzereigenen Platzhaltern ohne Neutralisierung | [Spec] §03 Transformation; INV-42 |
| Egress-Recheck | unabhängige zweite Prüfung des ausgehenden Texts; nur er erzeugt die freigegebene Payload | verbleibende Treffer | [Spec] §02 Schritt 5; INV-06; ADR-018 |
| Output-Filter | Prüfung der vollständig gepufferten Antwort mit denselben Schutzprinzipien (Normalizer, Regeln, Klassifizierer); bekannte Platzhalter zulässig | neue sensible Daten (sperren oder redigieren), Toolcalls, ungültiges Schema | [Spec] §03 Output, Verarbeitungsstrategie 6; INV-10 |

Der Inferenz-Adapter liefert nur das Rohresultat; die Bewertung liegt im Kern. Damit bleibt die Wahl zwischen Offsets und Zitat-Auflösung eine Eigenschaft des gepinnten Classifier-Profils (ADR-010). [AV] 6.2

## 7. Ablauf einer Anfrage in Kurzform

Die acht Schritte aus Master v0.2 §02 sind in `architekturvalidierung.md` Abschnitt 5 auf zwölf Stufen L1 bis L12 mit Sequenzdiagramm und Fehlerpfad-Matrix abgebildet. Für diese Übersicht reicht:

1. Ingress, Authentisierung, Mandant aus der Identität, Limits (L1 bis L3).
2. Striktes Schema, Policy-Snapshot laden, Audit-Start schreiben (L4 bis L6).
3. Privacy Engine: Analyse, Entscheid, Transformation, Egress-Recheck (L7, L8).
4. Egress-Gate mit Audit-Eintrag, Provider-Aufruf ohne Retry nach Sendebeginn (L9, L10).
5. Antwort puffern und prüfen, Audit-Abschluss, erst dann Antwort an den Client (L11, L12).

## 8. Ziel-MVP gegenüber Demo-Schnitt D1

Der Demo-Schnitt D1 ist in Team-Charter §13 verbindlich festgelegt. Er ist kein Produktivsystem, verarbeitet nur synthetische Daten und zeigt seine Grenzen in der Oberfläche. Die Tabelle übernimmt D1 und ordnet jede Abweichung ein.

| Bereich | Ziel-MVP (Master v0.2) | Demo D1 (Charter §13) | Einordnung |
|---|---|---|---|
| Laufzeit | modularer Monolith, Profil `split` mit getrennten Rollen und Netzwerkregeln; Inferenzserver im privaten Netz | ein Prozess: FastAPI liefert API und gebaute Web-UI aus; Start mit einem Befehl | konform mit §02 («erst bei gemessenem Bedarf aufteilen»); entspricht Profil `all-in-one` [AV] 4.4 |
| Ingress und TLS | eigener Ingress mit TLS, Bodylimit, Rate-Limit vor Auth | kein separater Ingress; Bodylimit im Gateway | Annahme A1: Demo läuft nur lokal; TLS und Ingress entfallen, Bodylimit bleibt Pflicht |
| Speicher | PostgreSQL mit RLS, `FORCE`, getrennte DB-Rollen | SQLite; Protokoll nur Metadaten; keine Rohtexte in DB, Logs, Fehlern | ÄV-1: SQLite ohne RLS nur für D1 mit einem Mandanten; app-seitige Mandantenregeln gemäss `mandantenkontext-token-bis-datenbank.md` (Annahme A6 dort). Nicht pilotfähig |
| Anmeldung | OIDC Code und PKCE über etablierten IdP, MFA für Admins; API-Schlüssel mit Präfix und HMAC-Digest | lokaler Demo-Administrator (Passwort aus Konfiguration, Session-Cookie, CSRF-Schutz); API-Schlüssel mit Präfix, HMAC und Pepper | ÄV-2: widerspricht §02 Stack («keine selbst entwickelte Passwortauthentisierung») und P01; zulässig nur im Demo, Ablösung durch OIDC vor Pilot. API-Schlüssel konform mit §04 |
| Mandanten | mehrere Mandanten, Teams, Rollenmodell mit Vier-Augen-Prinzip | ein Mandant, ein Administrator | Teilumfang; Mandant trotzdem nur serverseitig (L4). Annahme A3: Das Vier-Augen-Prinzip (§03, §04) gilt für produktive Lockerungen; D1 ist nicht produktiv und setzt es nicht um |
| Control Plane | Endpunkte aus §06 (Policies, Aktivierung, Audit, Usage, Servicekonten, Schlüssel, Provider-Konfiguration, Health) | Richtlinie lesen und ändern (versioniert), Protokoll, Anbieter verbinden, API-Schlüssel erstellen und widerrufen, Nutzungszahlen, Health | Teilumfang; kein Rollenmodell, kein Supportzugriff |
| Anbieter | P05: OpenAI-kompatibler externer Endpunkt und lokaler OpenAI-kompatibler Inferenzserver; Fake Provider für Tests | schmale Adapter für OpenAI, Anthropic, Google Gemini; Demo-Anbieter ohne Netzwerk als Standard; echte Anbieter nur mit Kundenschlüssel und synthetischen Daten | Demo-Anbieter konform mit §08 (Fake Provider). ÄV-3: Anthropic- und Gemini-Adapter erweitern P05 gemäss Inhaberentscheid (Charter §9); ADR-011 ist anzupassen. Echte Anbieter ohne Providerfreigabe nach §09 sind offen (GAP-PRV-13 in `docs/privacy/datenschutz-design.md`). Lokale Generationsroute nicht in D1 |
| Erkennung | hybrid: deterministische Regeln plus lokaler LLM-Klassifizierer (P03), DE/EN/FR | Regeln gemäss Charter §13; lokaler Klassifizierer über Ollama optional zuschaltbar; ohne Modell eine sichtbar gekennzeichnete Namensheuristik | ÄV-4: Klassifizierer optional statt Pflicht. Regel R1 (Annahme): Das Profil wird beim Start festgelegt und im Protokoll als Profilversion geführt. Ist der Klassifizierer konfiguriert und fällt aus, gilt fail closed (503 `PRIVACY_UNAVAILABLE`), kein Wechsel auf die Heuristik |
| Entscheidung, Transformation | BLOCK vor REDACT vor PSEUDONYMIZE vor ALLOW; Platzhalter je Anfrage; Egress-Recheck; Output-Filter; keine Reidentifikation | wie MVP; Oberfläche erklärt Platzhalter | konform |
| Data Plane | `POST /v1/chat/completions`, `GET /v1/models`, `POST /api/v1/privacy/preview` | gleiche Endpunkte, nicht streamend, ohne Tools, Grenzen aus §06 | konform |
| Secret Store | KMS-gestützter Secret Store, Schlüssel write-only über API | in Charter §13 nicht festgelegt | offen, siehe Offene Punkte |
| Observability | OpenTelemetry nur mit Metadaten-Allowlist | keine externe Telemetrie; Logs nur Metadaten | konform mit INV-14, INV-19 |
| Qualität | T01 bis T20, Benchmark, Pentest vor Pilot | Unit-, API-, E2E-Tests, CI grün, Invarianten als Review-Checkliste | Teilumfang; Pentest, Lasttest, Goldset ausdrücklich offen |

Architekturfolge: D1 nutzt dieselben Ports wie das Ziel-MVP (Persistenz, Identität, Klassifizierer, Provider). Der Wechsel auf PostgreSQL und OIDC tauscht Adapter, nicht den Kern. Das ist eine Annahme (A2), die beim Umsetzungsreview zu prüfen ist.

## 9. Bewusste Grenzen

1. Gateway AI kontrolliert nur den Verkehr durch seine API. Direkte Aufrufe von ChatGPT, Claude oder Gemini über deren Apps oder eigene Schlüssel der Nutzenden umgehen es. [Spec] §04 Grenzen
2. Semantisch unerkannte Geheimnisse und Freitext über sensible Umstände können durchgehen. Hochrisikodaten sind im MVP für echte Kunden ausgeschlossen. [Spec] §03
3. Bei kompromittiertem Host kann Software allein keine Vertraulichkeit garantieren; physisches Löschen des Arbeitsspeichers ist in Python nicht garantiert. [Spec] §02
4. Nach einem genehmigten Versand kann der Provider-Aufruf nicht zurückgenommen werden. Bei Fehler danach wird die Antwort gesperrt und das Ereignis dokumentiert. [Spec] §03 Fail closed

## 10. Detaildokumente

### docs/architecture

| Dokument | Zweck |
|---|---|
| [anfrage-lebenszyklus-und-fehlerpfade.md](anfrage-lebenszyklus-und-fehlerpfade.md) | Ablauf von `POST /v1/chat/completions` und Preview über die acht Schritte aus §02 mit allen Fehlerpfaden. |
| [architekturvalidierung.md](architekturvalidierung.md) | Prüft die Spec-Architektur und leitet die Zielarchitektur ab: C4-Sichten, Lifecycle L1 bis L12, Modulschnitt, Ports, Importregeln, ADR-Liste. |
| [api-vertrag.md](api-vertrag.md) | Begründet die Designentscheide des OpenAPI-Entwurfs und listet die Abweichungen API-ABW-nn gegenüber §06. |
| [datenmodell-und-mandantentrennung.md](datenmodell-und-mandantentrennung.md) | PostgreSQL-Entwurf mit RLS, DB-Rollen, Audit-Tabellen und Retention als Grundlage für ADR-005 bis ADR-007. |
| [lokale-ki-architektur.md](lokale-ki-architektur.md) | Analyse und Zielbild des lokalen Klassifizierers: Modellkandidaten, Laufzeit, Spike-Hypothesen, Lücken GAP-LAI-nn. |
| [skalierbarkeit-und-kapazitaet.md](skalierbarkeit-und-kapazitaet.md) | Lastmodell, Engpassanalyse und Kapazitätsrechnung mit gekennzeichneten Annahmen, ohne eigene Inferenzmessung. |
| [tech-stack-und-lizenzen.md](tech-stack-und-lizenzen.md) | Bibliotheken und Modelle mit Version, Lizenz, Sicherheitsstatus und Update-Strategie (Stand 14.12.2026). |

### docs/security

| Dokument | Zweck |
|---|---|
| [../security/threat-model.md](../security/threat-model.md) | Schutzgüter, Angreifer, Vertrauensgrenzen, STRIDE, Risiken RISK-SEC-nn und Leak-Pfade LP-nn für den MVP. |
| [../security/sicherheitsinvarianten.md](../security/sicherheitsinvarianten.md) | Prüfbare Invarianten INV-01 bis INV-42 als Merge-Gate für jeden Pull Request. |
| [../security/dateninventar.md](../security/dateninventar.md) | Alle Datenarten mit Ort, Lebensdauer und Personenbezug als Basis für Canary-Tests und Retention. |
| [../security/vertiefungen/01-klassifikator-injektion.md](../security/vertiefungen/01-klassifikator-injektion.md) | Vertiefung zu Anweisungen im Nutzertext gegen den lokalen Klassifizierer. |
| [../security/vertiefungen/02-mandantenbruch.md](../security/vertiefungen/02-mandantenbruch.md) | Vertiefung zu Mandantenbruch über API, Datenbank, Pool und Hintergrundjobs. |

### docs/design

| Dokument | Zweck |
|---|---|
| [../design/api/chat-completions.md](../design/api/chat-completions.md) | Vertragsnotiz zu `POST /v1/chat/completions` als Grundlage für Tests und Client-Dokumentation. |
| [../design/api/fehlerkatalog.md](../design/api/fehlerkatalog.md) | Auslöser, HTTP-Status, Meldungstext und Wiederholbarkeit der zehn Fehlercodes aus §06. |
| [requests](../design/api/examples/chat-completions-requests.json), [responses](../design/api/examples/chat-completions-responses.json), [errors](../design/api/examples/errors.json) | Synthetische Beispielanfragen, -antworten und Fehlerbeispiele ohne Rohwerte aus der Anfrage. |
| [../design/observability/audit-ereignisse.md](../design/observability/audit-ereignisse.md) | Feinschema, Ereignistypen und Zustandsfolge der Audit-Ereignisse der Data Plane. |
| [../design/observability/audit-event.schema.json](../design/observability/audit-event.schema.json) | Maschinenlesbares JSON-Schema eines Audit-Ereignisses. |
| [../design/observability/log-regeln-und-schwaerzungsfilter.md](../design/observability/log-regeln-und-schwaerzungsfilter.md) | Erlaubte Log-Felder und Schwärzungsfilter für Gateway, Control Plane und Inferenzdienst. |
| [../design/pipeline/classifier/ausgabeschema-und-validierung.md](../design/pipeline/classifier/ausgabeschema-und-validierung.md) | Ausgabeschema des Klassifizierers in der Zitat-Variante und Prüfkette der Engine. |
| [../design/pipeline/policy/policy-schema.md](../design/pipeline/policy/policy-schema.md) | Policy-Datenmodell und JSON Schema für `policies.definition_json`. |
| [../design/pipeline/policy/auswertungssemantik.md](../design/pipeline/policy/auswertungssemantik.md) | Vorrangregel, Überlappung und Gesamtentscheid der Policy Engine. |
| [../design/recognizers/names/person-name.md](../design/recognizers/names/person-name.md) | Erkennungstyp PERSON samt Annotation und Namensheuristik für D1. |
| [../design/platform/auth/mandantenkontext-token-bis-datenbank.md](../design/platform/auth/mandantenkontext-token-bis-datenbank.md) | Weg des Mandantenkontexts von Schlüssel oder Session bis in jede Datenbanktransaktion, inklusive Umfang in D1. |
| [../design/platform/auth/api-schluessel-format-und-speicherung.md](../design/platform/auth/api-schluessel-format-und-speicherung.md) | Format, Prüfsumme, HMAC-Digest und Pepper der Gateway-API-Schlüssel (MVP und D1). |
| [../design/platform/data/schema-identitaet-und-mandanten.md](../design/platform/data/schema-identitaet-und-mandanten.md) | Schema für Mandanten, Identitäten, Servicekonten und Schlüssel; DDL-Entwürfe [schema-identity-tenancy.sql](../design/platform/data/schema-identity-tenancy.sql) und [rls-policies.sql](../design/platform/data/rls-policies.sql), nicht ausgeführt. |
| [../design/platform/ops/bereitstellungsvarianten.md](../design/platform/ops/bereitstellungsvarianten.md) | Betriebsentscheide je Variante: gemeinsamer Dienst, dedizierte Instanz, On-Premises. |
| [../design/platform/ops/compose-aufbau.md](../design/platform/ops/compose-aufbau.md) | Compose-Dienste, Netze und Profile für Entwicklung und Pilot; Referenzdatei [compose.reference.yaml](../design/platform/ops/compose.reference.yaml). |
| [../design/platform/supply-chain/ci-pipeline-stufen-und-pflichtpruefungen.md](../design/platform/supply-chain/ci-pipeline-stufen-und-pflichtpruefungen.md) | CI/CD-Stufen, Pflichtprüfungen und Abbruchregeln. |
| [../design/providers/kanonisches-anfrage-und-antwortmodell.md](../design/providers/kanonisches-anfrage-und-antwortmodell.md) | Anbieterneutrales Datenmodell zwischen Privacy Engine und Provider-Adaptern. |
| [../design/providers/port-provider-adapter-und-fehlerklassen.md](../design/providers/port-provider-adapter-und-fehlerklassen.md) | Vertrag `ProviderAdapter`, Sendezustand und Abbildung der Fehlerklassen auf 502 und 504. |

### docs/infrastructure

| Dokument | Zweck |
|---|---|
| [../infrastructure/infrastrukturplanung.md](../infrastructure/infrastrukturplanung.md) | Netzwerkzonen, Flussmatrix, Egress-Klassen, CI/CD, Secret-Management, Backup und Betriebshärtung «keine Rohtexte». |

Ergänzend: Architekturentscheide unter [../adr/README.md](../adr/README.md); Anbieter-Spezifikationen unter `docs/providers/`.

## 11. Offene Punkte

| Nr. | Punkt | Vorschlag |
|---|---|---|
| OP-1 | Die Vertrauensgrenzen sind in `architekturvalidierung.md` (TB-01 bis TB-13) und `threat-model.md` (TB-01 bis TB-11) unterschiedlich nummeriert. Diese Seite nutzt deshalb die Namen aus Master v0.2 §02. | Eine Nummerierung festlegen; Teil der geplanten Konsistenzprüfung `docs/konzeption/konsistenzpruefung-architektur.md` (noch nicht vorhanden). |
| OP-2 | Der Provider-Port heisst in `architekturvalidierung.md` `ProviderPort`, im Design `ProviderAdapter`. | Einen Namen festlegen, vor Umsetzung von ROUTE-01. |
| OP-3 | ADR-011 sieht einen OpenAI-kompatiblen Adapter vor; D1 verlangt OpenAI, Anthropic und Gemini (ÄV-3). Unter `docs/providers/` fehlt eine Adapter-Spezifikation für Gemini. | ADR-011 auf Mehranbieter erweitern; Gemini-Adapter-Spezifikation ergänzen. |
| OP-4 | Ablage der Anbieter-Schlüssel im Demo D1 ist nicht festgelegt (Secret Store, Datei-Mount oder Umgebungsvariable). | Entscheid vor Umsetzung; Vorgabe INV-28 und INV-29 gilt auch im Demo. |
| OP-5 | ÄV-1 (SQLite), ÄV-2 (lokaler Demo-Administrator) und ÄV-4 (Klassifizierer optional, Regel R1) brauchen die Bestätigung von Chefarchitekt und PO am Phasentor 1. | Am Gate 1 bestätigen und als Demo-Ausnahmen mit Ablaufdatum «vor Pilot» führen. |
| OP-6 | Die Kennung «D1» ist doppelt belegt: Demo-Schnitt (Charter §13) und Datenart «Rohprompt, Verlauf, rohe Modellantwort» in `docs/privacy/datenschutz-design.md` (D1 bis D14, zugeordnet in `dateninventar.md` Abschnitt 8). | Im Demo-Kontext immer «Demo-Schnitt D1» schreiben. |
| OP-7 | D1 nennt Python 3.12; ADR-021 schlägt eine neuere Basisversion vor. | ADR-021 vor dem ersten Umsetzungs-PR entscheiden. |
| OP-8 | Charter §13 legt für D1 keine Spracherkennung fest; §03 verlangt im externen MVP «unbekannte Sprache blockieren». | Für D1 den Standardwert `unknown_language: block` übernehmen und die erkannte Sprache sichtbar anzeigen; vor Umsetzung bestätigen. |
