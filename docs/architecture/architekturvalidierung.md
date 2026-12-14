# Architekturvalidierung und Zielarchitektur MVP

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Software-Architekt · Bezug: Master-Spezifikation v0.2

## 1. Zweck, Methode, Lesehilfe

Dieses Dokument prüft die in Master v0.2 §02 (ergänzend §03, §06, §08) vorgeschlagene Architektur und leitet daraus eine umsetzbare Zielarchitektur für den MVP ab. Details zu lokaler KI, Datenmodell/RLS, Threat Model, Infrastruktur und API-Schema gehören zu den jeweiligen Tracks und werden hier nur an den Schnittstellen behandelt.

Kennzeichnungen:

- **[Spec]** Aussage stützt sich direkt auf die genannte Spec-Stelle.
- **[V]** Vorschlag, der über die Spec hinausgeht (Entscheid nötig, meist per ADR).
- **[A]** Annahme, die zu messen oder zu bestätigen ist. Alle Zahlenwerte ohne Spec-Verweis sind Startwerte **[A]**.
- **UNVERIFIZIERT (Modellwissen)**: Aussage über ein Drittprodukt, die nicht gegen eine Quelle geprüft werden konnte.

Geprüfte Drittprodukt-Fakten (Abruf 14.12.2026): Abschnitt 12.

Kernaussagen:

1. Der modulare Monolith wird **bestätigt**, aber als **ein Image mit drei Prozessrollen** (`data`, `control`, `jobs`). Nur so lassen sich die in §02 und §08 verlangten getrennten Berechtigungen und Netzwerkregeln technisch durchsetzen.
2. Der Request Lifecycle der Spec ist tragfähig, lässt aber den Zeitpunkt des Audit-Starts, den Umfang des Egress-Rechecks und mehrere Fehlerpfade offen. Die Zielarchitektur definiert **12 Stufen**, ein **Audit-Modell mit drei Ereignissen** und **typisierte Belege** (Receipts), welche die Reihenfolge «Audit → Egress → Audit → Antwort» im Code erzwingen.
3. Zwei Arbeitshypothesen werden präzisiert: **H5** (Vite-SPA mit BFF im Gateway) wird bestätigt; **H6** (Redis-kompatibler Zähler-Dienst) wird zu «`CounterPort`, PostgreSQL zuerst, Valkey bei gemessenem Bedarf» geändert.

## 2. Bewertung der Architekturentscheide der Spec

Urteil: **B** = bestätigt, **BA** = bestätigt mit Auflage, **Ä** = Änderung empfohlen.

| ID | Entscheid (Spec-Stelle) | Urteil | Begründung / Auflage |
|---|---|---|---|
| AE-01 | Modularer Monolith für API, Control Plane, Privacy Engine (§02 Architekturentscheidung) | BA | Passt zu Teamgrösse und Zeitrahmen (§11: zwei Entwickler, 12–16 Wochen als Hypothese). Auflage: ein Image, drei Prozessrollen (4.4); Modulgrenzen als CI-Gate (6.3). |
| AE-02 | Lokaler Inferenzserver als isolierter Dienst im internen Netz (§02, §08 Local AI Deployment) | B | Einzige Komponente mit grundlegend anderem Ressourcenprofil (GPU) und eigener Vertrauenszone; die Trennung ist zwingend. |
| AE-03 | Privacy-Classifier und lokaler Generationsserver mit getrennten Rollen/Konfigurationen (§02, §08) | BA | Auflage: zwei verschiedene Ports im Code (`LocalClassifier` gegenüber `ProviderPort`), getrennte Endpunkte und Client-Objekte; kein gemeinsamer HTTP-Client, keine gemeinsame Konfiguration. |
| AE-04 | «Erst bei gemessenem Bedarf aufteilen» (§02) | BA | Auflage: Messgrössen und Schwellen jetzt festlegen, Stufenmetriken ab dem ersten Slice erheben (Abschnitt 10). |
| AE-05 | Datenebene und Admin-Ebene über getrennte Routen, Berechtigungen, Netzwerkregeln (§02) | Ä | Routen allein trennen weder DB-Rechte noch Egress. Empfehlung: Schnitt nach Fähigkeit statt nach URL-Präfix, getrennte Prozesse und DB-Rollen (4.4). Preview und Verbindungstest gehören zur Data Plane (GAP-ARCH-06). |
| AE-06 | Optional dedizierte Datenebene je Kunde (§02) | BA | Nicht MVP. Auflage: Data Plane bleibt zustandslos und per Konfiguration an einen Tenant bindbar; Details per ADR (GAP-ARCH-13). |
| AE-07 | Python/FastAPI, Pydantic, SQLAlchemy + Alembic (§02 Stack) | BA | Auflage: eigenes striktes JSON-Parsing und eigene Fehlerabbildung statt Framework-Defaults (7.2, 7.4); Versionen siehe H1. |
| AE-08 | TypeScript/React, «z. B. Next.js» (§02 Stack) | Ä | Vite-SPA + BFF im Gateway: keine zweite Server-Laufzeit, die Rohtexte verarbeitet oder loggen könnte (Abschnitt 8, H5). |
| AE-09 | PostgreSQL mit RLS (§02, §05) | B | Schnittstellenauflage: keine DB-Transaktion über Inferenz- oder Provider-Aufrufe hinweg; je DB-Rolle ein eigener Pool (7.6). |
| AE-10 | Redis-kompatibler Dienst nur für Zähler (§02 Stack) | Ä | Durchsatz ist durch die lokale Inferenz begrenzt; ein eigener Dienst ist für den MVP nicht nötig. `CounterPort` mit PostgreSQL-Adapter, Valkey messbasiert (H6). |
| AE-11 | Ollama als Entwicklungsadapter, llama.cpp/vLLM später, austauschbar (§02, §03) | BA | Auflage: Adapter liefern das **Rohresultat**; Schema-, Span- und Vollständigkeitsprüfung liegen im reinen Kern (AE-21). |
| AE-12 | Presidio optional und austauschbar (§02, §03) | B | Als weiterer Detektor hinter derselben internen Detektor-Schnittstelle; kein Bestandteil des MVP-Kerns. |
| AE-13 | OIDC über etablierten IdP, KMS/Secret Store, OpenTelemetry mit Metadaten-Allowlist (§02) | BA | Auflage: keine HTTP-/DB-Auto-Instrumentierung, nur manuelle Spans mit Attribut-Allowlist (7.4). |
| AE-14 | Direkte Provideradapter, LiteLLM nur per ADR (§02) | B | P05 verlangt zwei OpenAI-kompatible Adapter (§01); das ist **eine** Implementierung mit zwei Egress-Profilen (extern, lokal). Siehe H7. |
| AE-15 | Request Lifecycle in 8 Schritten (§02) | BA | Reihenfolge korrekt. Auflage: Audit-Start und Egress-Freigabe als eigene Stufen, typisierte Belege, definierte Abbruchsemantik (Abschnitt 5). |
| AE-16 | Konsistente, versionierte Momentaufnahme von Policy und Modellfreigabe (§02 Schritt 3) | BA | Auflage: `PolicySnapshot` als unveränderliches Objekt, in einer Read-Transaktion geladen und explizit durchgereicht; Liveness-Prüfung der Route unmittelbar vor Egress (7.8). |
| AE-17 | Unabhängige erneute Prüfung nach Transformation (§02 Schritt 5, §03 Verarbeitungsstrategie 5) | BA | Umfang ist undefiniert (GAP-ARCH-03). Auflage: Recheck arbeitet auf dem tatsächlich ausgehenden Text und ist die einzige Quelle des Typs `ApprovedEgressPayload`. |
| AE-18 | Antwort vollständig puffern, keine Tools, kein Streaming (§02 Schritt 7, §06) | B | Voraussetzung für einen prüfbaren Output-Filter. Auflage: hartes Grössenlimit für Providerantworten. |
| AE-19 | Auditabschluss vor Rückgabe der Antwort (§02 Schritt 8, §04 Audit und Fehler) | BA | Auflage: Abschluss gegen Abbruch abgeschirmt, begrenzte Wiederholung, Reconciler für verwaiste Requests, HTTP-Code definieren (GAP-ARCH-02). |
| AE-20 | Acht Vertrauensbereiche (§02 Trust Boundaries) | BA | Es fehlen Ingress/WAF (sieht Rohtext), Zähler-Store, die Grenze Data/Control Plane, lokaler Generationsserver und Build-Pipeline (4.5, GAP-ARCH-12). |
| AE-21 | Detector-Port `classify(text, context) -> DetectionResult` (§03) | Ä | Liefert der Adapter bereits ein geparstes Resultat, liegt die sicherheitskritische Validierung ausserhalb des Kerns. Empfehlung: `-> ClassifierResponse` (roh), Validierung im Kern (6.2). |
| AE-22 | Kein Response-Idempotency-Cache, keine Retries bei unklarem Providerzustand (§06 Fehlervertrag) | B | Konsistent mit «kein persistenter Antwortspeicher». Präzisierung in 7.7. |
| AE-23 | Separate Egress-Policy «nur für Router» (§08 Baseline) | BA | Im Monolithen ist der Router ein Modul, kein Prozess. Auflage: Egress nur für die Rolle `data` und nur über einen Egress-Proxy mit Host-Allowlist; Auslagerung des Routers als Evolutionsoption (GAP-ARCH-11). |
| AE-24 | Docker Compose lokal, Kubernetes keine MVP-Voraussetzung (§08) | B | Zielarchitektur ist orchestratorneutral: Rollen über Umgebungsvariable, Jobs als Einmalbefehle. |
| AE-25 | Monorepo-Struktur (§12) | BA | Siehe H2 und Abschnitt 6: zusätzliches Paket für Inferenzadapter, Architekturtests, `spikes/`. |
| AE-26 | Fehlervertrag mit festen Codes (§06) | BA | Für mehrere Fail-closed-Pfade fehlen Codes (GAP-ARCH-02). |
| AE-27 | `/health/live`, `/health/ready` intern, ohne Konfigdetails (§06) | BA | Auflage: Readiness der Rolle `data` ist nur erfüllt, wenn DB (Lesen und Audit-Schreiben), Classifier mit gepinntem Digest und Zähler erreichbar sind. |

## 3. Architekturtreiber und Invarianten

Aus den Leitplanken (Master v0.2 «Verbindliche Leitplanken», §03 Fail closed, §04 Audit und Fehler) abgeleitete Architektur-Invarianten. Jede ist durch einen Mechanismus in diesem Dokument abgedeckt.

| ID | Invariante | Mechanismus |
|---|---|---|
| INV-ARCH-01 | Kein Byte verlässt das Gateway Richtung Provider ohne erfolgreichen Recheck und durable Egress-Freigabe. | `ApprovedEgressPayload` + `EgressAuthorization` als Pflichtparameter von `ProviderPort.complete` (6.2) |
| INV-ARCH-02 | Keine Antwort wird freigegeben ohne Output-Filter und committeten Audit-Abschluss. | `ReleasableResponse` + `AuditCompletionReceipt` (6.2) |
| INV-ARCH-03 | Genau ein `PolicySnapshot` pro Request, von Stufe L5 bis L12. | explizite Parameterübergabe, kein globaler Lookup (7.8) |
| INV-ARCH-04 | Rohtext existiert nur im Speicher der Rohtext-Zone (4.5) und nur für die Dauer des Requests. | `SensitiveText`, Logging-Allowlist, kein Cache, Canary-Tests (7.3, 7.4) |
| INV-ARCH-05 | Der Privacy-Kern hat keine Netz-, DB-, Datei- oder Log-Seiteneffekte. | Importverträge + Laufzeittest (6.3) |
| INV-ARCH-06 | Jeder unerwartete Fehler endet in einer Sperre, nie in einer Weiterleitung. | zentrale Fehlerabbildung, keine Fail-open-Schalter (7.1, 7.2) |
| INV-ARCH-07 | Tenant-Kontext stammt ausschliesslich aus der authentisierten Identität. | `TenantContext` nur durch `IdentityPort` erzeugbar (§01 P02) |

## 4. Zielarchitektur

Die C4-Sichten sind als Mermaid-Flowcharts gezeichnet (robuster in der GitHub-Darstellung als die experimentelle C4-Syntax).

### 4.1 C4 Ebene 1 — Kontext

```mermaid
flowchart TB
    member["Fachmitarbeitende<br/>Webchat im Browser"]
    admin["Tenant Owner, Policy Admin, Auditor<br/>Admin-UI im Browser"]
    svc["Interne Anwendung des Kunden<br/>Servicekonto mit API-Key"]
    ops["Platform Operator<br/>Betrieb, kein Rohtextzugriff"]

    subgraph sys["Systemgrenze Gateway AI"]
        gw["Gateway AI<br/>Text-API, Webchat, Control Plane,<br/>Privacy Engine, lokale Klassifizierung"]
    end

    idp["Identity Provider<br/>OIDC"]
    prov["Freigegebener externer LLM-Provider<br/>OpenAI-kompatibel"]
    lgen["Lokaler Generationsserver<br/>OpenAI-kompatibel, optional"]
    sec["KMS und Secret Store"]
    obs["Observability-Backend<br/>nur Metadaten"]

    member -->|"HTTPS, Session-Cookie"| gw
    admin -->|"HTTPS, Session-Cookie, MFA am IdP"| gw
    svc -->|"HTTPS, Bearer Gateway-Token"| gw
    ops -->|"Deployment, Runbooks"| gw
    gw -->|"OIDC Code + PKCE"| idp
    gw -->|"nur transformierter Text"| prov
    gw -->|"nur gemäss lokaler Policy"| lgen
    gw -->|"Provider-Secrets lesen und schreiben"| sec
    gw -->|"Metriken und Traces mit Allowlist"| obs
```

Der lokale Classifier liegt innerhalb der Systemgrenze, der lokale Generationsserver ausserhalb: er ist eine freigegebene Modellroute mit eigener Policy und keine pauschale Ausnahme (Master v0.2 §03 Datenklassen).

### 4.2 C4 Ebene 2 — Container

```mermaid
flowchart TB
    browser["Web-SPA<br/>React, TypeScript, statisch<br/>Chatverlauf nur im Browser-RAM"]
    client["API-Client des Kunden"]

    subgraph edge["Zone Edge"]
        ingress["Ingress / Reverse Proxy<br/>TLS, Bodylimit, Rate-Limit vor Auth,<br/>liefert SPA-Assets aus"]
    end

    subgraph appzone["Zone App, privat"]
        dp["Gateway Rolle data<br/>Python, FastAPI<br/>Chat-API, Preview, Privacy Engine, Provider-Router"]
        cp["Gateway Rolle control<br/>gleiches Image<br/>Admin-API, OIDC-Login, Sessions"]
        jobs["Gateway Rolle jobs<br/>gleiches Image, Einmalbefehle<br/>Reconciler, Retention, Löschaufträge"]
    end

    subgraph aizone["Zone Local AI, privat, kein Egress"]
        cls["Classifier-Inferenzserver<br/>gepinntes Modell, nur Klassifizierung"]
    end

    subgraph datazone["Zone Daten, privat"]
        pg[("PostgreSQL<br/>RLS, nur Metadaten")]
        ctr[("Zähler-Store<br/>MVP in PostgreSQL, optional Valkey")]
    end

    subgraph egresszone["Zone Egress"]
        eproxy["Egress-Proxy<br/>Host- und Port-Allowlist"]
    end

    idp["Identity Provider"]
    secst["Secret Store"]
    prov["Freigegebener Provider"]
    lgen["Lokaler Generationsserver"]

    browser --> ingress
    client --> ingress
    ingress -->|"/v1, /bff/chat, Preview"| dp
    ingress -->|"/api/v1, /bff/auth"| cp
    dp -->|"Rohtext-Segmente, internes Netz"| cls
    dp -->|"Rolle gw_data lesen, gw_audit anfügen"| pg
    dp --> ctr
    dp -->|"Secrets lesen"| secst
    dp -->|"ApprovedEgressPayload"| eproxy
    eproxy --> prov
    dp -->|"gemäss lokaler Policy"| lgen
    cp -->|"Rolle gw_control"| pg
    cp -->|"Secrets schreiben, write-only"| secst
    cp --> idp
    jobs -->|"Rolle gw_maint"| pg
```

Zwischen `data` und `control` gibt es **keine direkten Aufrufe**. Die Kopplung läuft ausschliesslich über versionierte Konfiguration in PostgreSQL: `control` schreibt unveränderliche Policy-Versionen und Aktivierungen, `data` liest sie. Fällt `control` aus, verarbeitet `data` weiter Anfragen mit dem letzten aktivierten Stand **[V]**. DB-Rollennamen sind Platzhalter; verbindlich ist Track data (ADR-005).

### 4.3 C4 Ebene 3 — Komponenten des Gateways

Pfeile zeigen die **erlaubte Importrichtung**. Alles nicht Gezeichnete ist verboten und wird in der CI geprüft (6.3).

```mermaid
flowchart TB
    subgraph gwapp["apps/gateway, Python-Paket gateway"]
        boot["bootstrap<br/>Composition Root je Rolle,<br/>Startup-Selbstprüfung"]
        apid["api.data<br/>Chat, Models, Preview"]
        apib["api.bff<br/>Login, Session, CSRF"]
        apic["api.control<br/>Policies, Keys, Routes, Audit"]
        jobsm["jobs<br/>Reconciler, Retention"]
        ucd["application.data<br/>ChatCompletionService,<br/>PreviewService"]
        ucc["application.control<br/>PolicyAdmin, KeyAdmin,<br/>RouteAdmin, AuditQuery"]
        dom["domain<br/>Principal, TenantContext, PolicySnapshot,<br/>ErrorCode, Receipts, Ports"]
        adp["adapters<br/>persistence, providers, classifier,<br/>secrets, counters, oidc"]
        plat["platform<br/>config, observability, deadline"]
    end

    priv["packages/privacy, gw_privacy<br/>reiner Kern ohne I/O"]
    inf["packages/inference, gw_inference<br/>Classifier-Adapter mit httpx"]

    boot --> apid
    boot --> apib
    boot --> apic
    boot --> jobsm
    boot --> adp
    apid --> ucd
    apib --> ucd
    apib --> ucc
    apic --> ucc
    jobsm --> ucc
    ucd --> dom
    ucc --> dom
    ucd --> priv
    ucc --> priv
    adp --> dom
    adp --> inf
    inf --> priv
    dom --> priv
    apid --> plat
    apib --> plat
    apic --> plat
    ucd --> plat
    ucc --> plat
    adp --> plat
```

`application.control` nutzt `gw_privacy` nur für reine Funktionen (Policy validieren, kompilieren, vergleichen). Alles, was den Classifier oder einen Provider benötigt, liegt in `application.data`.

### 4.4 Data Plane und Control Plane

Die Spec trennt über «Routen, Berechtigungen und Netzwerkregeln» (§02). Routen innerhalb eines Prozesses teilen sich jedoch DB-Rolle, Secret-Zugriff und Egress. Die Zielarchitektur schneidet deshalb **nach Fähigkeit**: Was Rohtext, den Classifier, Provider-Secrets (lesend) oder Provider-Egress berührt, ist Data Plane — unabhängig vom URL-Präfix.

| Aspekt | Rolle `data` | Rolle `control` | Rolle `jobs` |
|---|---|---|---|
| Routen | `POST /v1/chat/completions`, `GET /v1/models`, `POST /api/v1/privacy/preview`, Chat-Route des BFF, Verbindungstest einer Modellroute | übrige `/api/v1/*`, OIDC-Login/Callback/Logout | keine (Einmalbefehle) |
| Rohtext im Speicher | ja | nein | nein |
| Classifier-Zugriff | ja | nein | nein |
| Provider-Egress | ja, nur via Egress-Proxy | nein | nein |
| Secret Store | Provider-Secrets lesen | Provider-Secrets schreiben (write-only, §06) | nein |
| DB-Rechte (Schnittstelle zu Track data) | Konfiguration lesen, Audit anfügen, Zähler | Konfiguration schreiben, Admin-Events anfügen, Audit lesen | Retention, Löschaufträge, Reconciliation |
| Skalierung | horizontal, begrenzt durch Classifier-Kapazität | eine bis zwei Instanzen | zeitgesteuert |

Deployment-Profile: `split` (SaaS, Staging, Produktion) mit getrennten Prozessen und Netzwerkregeln; `all-in-one` (lokale Entwicklung, kleine On-Prem-Installation) mit einem Prozess, aber weiterhin getrennten Routern, DB-Rollen und Pools. Die Rolle wird beim Start über eine einzige Einstellung gewählt; es entsteht kein zweites Artefakt. Der Verbindungstest einer Modellroute (§07 Model Routes) sendet einen festen, serverseitig definierten synthetischen Text und durchläuft Egress-Gate und Audit wie jeder andere Egress.

### 4.5 Trust Boundaries und Rohtext-Zone

**Rohtext-Zone** = Endgerät des Clients, Ingress (TLS-Terminierung), Speicher des `data`-Prozesses, Speicher des Classifier-Inferenzservers. Alle anderen Komponenten sehen ausschliesslich Metadaten oder transformierten Text.

| ID | Grenze | Was überquert sie | Kontrolle in der Architektur |
|---|---|---|---|
| TB-01 | Client ↔ Ingress | Rohtext über TLS | Bodylimit, keine Body-Logs (§02 Schritt 1) |
| TB-02 | Ingress ↔ `data` | Rohtext | Ingress in eigener Betriebsverantwortung; keine WAF eines Dritten mit Body-Inspektion (GAP-ARCH-12) |
| TB-03 | `data` ↔ Classifier | Rohtext-Segmente, erlaubte Kategorien | internes Netz, Classifier ohne Egress, kein Token, keine Tools (§03 Detector-Port, §08) |
| TB-04 | `data` ↔ externer Provider | nur `ApprovedEgressPayload` | feste Endpunkte, Egress-Proxy, keine Redirects (§02 Schritt 6, §04 SSRF) |
| TB-05 | `data` ↔ lokaler Generationsserver | Text gemäss lokaler Policy | eigener Endpunkt, gleicher Lifecycle inkl. Audit (§03) |
| TB-06 | Gateway ↔ PostgreSQL | nur Metadaten | RLS, Rollen je Prozessrolle, kurze Transaktionen (§05) |
| TB-07 | Gateway ↔ Secret Store | Provider-Secrets | `data` liest, `control` schreibt; Werte als `SecretValue` (7.3) |
| TB-08 | `control` ↔ IdP | Identitäts-Token | Token bleiben serverseitig (§04 Auth und Schlüssel) |
| TB-09 | Gateway → Observability | Allowlist-Metadaten | nur Push, Attribut-Allowlist, kein Baggage (§08 Beobachtbarkeit) |
| TB-10 | `data` ↔ `control` | nichts direkt | Kopplung nur über versionierte DB-Konfiguration (4.2) |
| TB-11 | Gateway ↔ Zähler-Store | Tenant-/Actor-IDs, Zählwerte | keine Texte, im Canary-Scan enthalten (§10 T08) |
| TB-12 | Admin-Browser ↔ `control` | Metadaten | Admins sehen keine Rohinhalte (§02 Trust Boundaries) |
| TB-13 | Build-/Deploy-Pipeline → Laufzeit | Images, Konfiguration | signierte, gepinnte Artefakte (§04 Supply Chain; Tracks sec, infra) |

## 5. Request Lifecycle `POST /v1/chat/completions`

### 5.1 Zwölf Stufen (Abbildung auf die acht Schritte der Spec)

| Stufe | Inhalt | Spec-Schritt (§02) |
|---|---|---|
| L1 | Ingress: TLS, Bodylimit 64 KiB, Header-Limits, Lese-Timeout | 1 |
| L2 | Authentisierung (API-Key oder Session), `Principal` und `TenantContext` serverseitig | 1 |
| L3 | Admission: Rate-Limit, Concurrency-Limit, globale Last (7.6) | 1 (§02 Diagramm «Auth + Limits + Schema») |
| L4 | Striktes Parsing (doppelte Schlüssel, unbekannte Felder), Schema, Nachrichten-/Token-Limits, Budget-Reservation | 2 |
| L5 | `PolicySnapshot` laden: Policy-Version, Modellroute, Classifier-Profil, Systemvorlage | 3 |
| L6 | **Audit-Start** `request.started` (committet) | implizit, §04 Audit und Fehler |
| L7 | Analyse: Normalisierung, Rule Scanner parallel zur lokalen Klassifizierung, Validierung, Vereinigung, Policy-Entscheid | 2 (Normalisierung), 4 |
| L8 | Transformation, Egress-Recheck auf dem ausgehenden Text → `ApprovedEgressPayload` | 5 |
| L9 | **Egress-Gate**: Route und Provider noch aktiv? `egress.authorized` (committet) → `EgressAuthorization` | 6 («aktiv prüfen»), §04 |
| L10 | Provider-Call: neue Allowlist-Payload, fester Endpunkt, keine Redirects, kein Retry nach Sendebeginn | 6 |
| L11 | Antwort puffern (Grössenlimit), Schema prüfen, Output-Filter → `ReleasableResponse` | 7 |
| L12 | **Audit-Abschluss** `request.completed` (committet) → `AuditCompletionReceipt`, erst dann Antwort | 8 |

Warum drei Audit-Ereignisse **[V]**: §04 verlangt, dass bei einem Abschlussfehler nach Versand das «vorab geschriebene Start-Ereignis zur Rekonstruktion» dient. Ein einziges frühes Start-Ereignis kann nicht unterscheiden, ob ein Request in der Analyse abbrach oder ob bereits Daten an den Provider gingen. Genau diese Unterscheidung braucht die Incident Response («Umfang und Empfänger ermitteln», §04). `egress.authorized` ist deshalb ein eigener, vor dem Verbindungsaufbau committeter Eintrag. Alternative (zwei Ereignisse, Start erst unmittelbar vor Egress) ist in ADR-013 abzuwägen.

### 5.2 Sequenzdiagramm

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant I as Ingress
    participant G as Gateway Rolle data
    participant DB as PostgreSQL
    participant PE as Privacy Engine im Prozess
    participant D as Lokaler Classifier
    participant P as Freigegebener Provider

    C->>I: POST /v1/chat/completions
    I->>G: L1 Request mit Bodylimit 64 KiB
    G->>G: L2 Authentisieren, Tenant-Kontext
    G->>G: L3 Admission, L4 striktes Parsing und Schema
    G->>DB: L5 PolicySnapshot laden in einer Read-Transaktion
    DB-->>G: PolicySnapshot mit policy_id, Route, Profil
    G->>DB: L6 Audit-Start request.started, commit
    DB-->>G: AuditStartReceipt
    G->>PE: L7 inspect_input mit Segmenten und Snapshot
    par Deterministische Regeln
        PE->>PE: Normalisieren, Rule Scanner
    and Lokale Klassifizierung
        PE->>D: classify je Segment
        D-->>PE: Rohresultat als JSON
    end
    PE->>PE: Validieren, vereinigen, Policy-Entscheid
    alt BLOCK oder Analyse unvollständig
        PE-->>G: Blocked mit reason_code und category_counts
        G->>DB: L12 Audit-Abschluss request.completed blocked_input
        G-->>C: 403 POLICY_BLOCKED oder 503 PRIVACY_UNAVAILABLE
    else ALLOW, REDACT oder PSEUDONYMIZE
        PE->>PE: L8 Transformieren, Egress-Recheck
        PE-->>G: ApprovedEgressPayload
        G->>DB: L9 Egress-Gate, Route aktiv, egress.authorized, commit
        DB-->>G: EgressAuthorization
        G->>P: L10 Allowlist-Payload an festen Endpunkt
        P-->>G: Vollständige Antwort, gepuffert
        G->>PE: L11 inspect_output mit Antwort, Platzhaltern, Snapshot
        PE->>D: classify Antworttext
        D-->>PE: Rohresultat als JSON
        PE-->>G: ReleasableResponse oder Blocked
        G->>DB: L12 Audit-Abschluss request.completed, commit
        DB-->>G: AuditCompletionReceipt
        G-->>C: 200 gefilterte Antwort mit X-Privacy-Decision und X-Policy-Version
    end
```

### 5.3 Abbruch- und Abschlusssemantik

- **Client trennt die Verbindung:** vor L9 wird abgebrochen; ab L10 wird der Provider-Call abgebrochen, der Audit-Abschluss wird trotzdem geschrieben (gegen Cancellation abgeschirmt, eigenes Zeitbudget). Der Provider kann die Anfrage dennoch verarbeitet und verrechnet haben.
- **Geordnetes Herunterfahren (SIGTERM):** Readiness wird sofort negativ, laufende Requests werden bis zur Gesamt-Deadline beendet.
- **Prozessabsturz:** Es bleiben `request.started` oder `egress.authorized` ohne Abschluss zurück. Der Reconciler (Rolle `jobs`) fügt nach Ablauf der maximalen Deadline ein Ereignis `request.incomplete` an (kein UPDATE, passend zur Append-only-Schreibrolle in §05) und löst bei vorhandenem `egress.authorized` einen Alarm aus.
- **Audit-Schreibvorgänge** sind über einen eindeutigen Schlüssel (Tenant, Request, Ereignistyp) idempotent und dürfen innerhalb ihres Budgets wiederholt werden (Schnittstelle zu Track data).
- **Abschlussereignis:** `request.completed` trägt den Status (`released`, `blocked_input`, `blocked_output`, `failed_pre_egress`, `failed_post_egress`, `aborted_*`) und den `egress_state` (`none`, `authorized`, `attempted`). Requests, die vor L6 abgelehnt werden, erhalten ein einzelnes Ereignis `request.rejected`.

### 5.4 Fehlerpfad-Matrix

«Provider kontaktiert: ja» bedeutet: Es können Payload-Bytes gesendet worden sein; Verarbeitung und Verrechnung beim Provider sind möglich. Codes mit **(V)** stehen nicht im Fehlervertrag der Spec (§06) und sind Vorschläge an Track api (GAP-ARCH-02). «best effort» = Audit wird versucht; scheitert es, bleiben Metrik und Alarm.

| ID | Fehler | Zeitpunkt | Verhalten | HTTP / Code | Audit-Ereignis | Provider kontaktiert |
|---|---|---|---|---|---|---|
| F01 | Body grösser als Limit | L1 | Abbruch beim Lesen | 413 PAYLOAD_TOO_LARGE | keines (nur Metrik) | nein |
| F02 | Token fehlt, ungültig, abgelaufen, widerrufen | L2 | ablehnen | 401 UNAUTHENTICATED | keines im Tenant-Audit; Sicherheitsmetrik | nein |
| F03 | Scope fehlt, Modell-Alias nicht freigegeben | L2/L5 | ablehnen | 403 FORBIDDEN (bzw. 404 gemäss Track api) | `request.rejected` | nein |
| F04 | Rate-, Concurrency- oder Budgetlimit des Tenants | L3/L4 | ablehnen mit `Retry-After` | 429 RATE_LIMITED | aggregierter Zähler, kein Einzelereignis **[V]** | nein |
| F05 | Zähler-Store nicht erreichbar | L3 | fail closed (§08: keine Fail-open-Option) | 503 SERVICE_UNAVAILABLE (V) | keines; Alarm | nein |
| F06 | Schemafehler: unbekanntes Feld, doppelter Schlüssel, `stream: true`, Tools, System-Rolle, Limits | L4 | ablehnen, ohne Eingabe zu spiegeln | 400 INVALID_REQUEST | `request.rejected` | nein |
| F07 | Policy fehlt, Snapshot inkonsistent, Route nicht freigegeben, DB nicht lesbar | L5 | blockieren (§02 Schritt 3) | 503 POLICY_UNAVAILABLE (V) | `request.completed` failed_pre_egress, best effort | nein |
| F08 | Audit-Start nicht schreibbar | L6 | blockieren, Analyse startet nicht (§04) | 503 AUDIT_UNAVAILABLE (V) | keines möglich; Alarm | nein |
| F09 | Classifier nicht erreichbar, Timeout, OOM, Warteschlange voll | L7 | fail closed (§03, T03, T16) | 503 PRIVACY_UNAVAILABLE, `Retry-After` bei Überlast | `request.completed` failed_pre_egress | nein |
| F10 | Modellresultat ungültig: Schema, Trunkierung, `status` nicht `complete`, Span stimmt nicht mit Textslice überein | L7 | sperren (§03) | 503 PRIVACY_UNAVAILABLE; Abgrenzung zu 403 offen (GAP-ARCH-02) | `request.completed` failed_pre_egress | nein |
| F11 | Sprache unbekannt, Überlänge für Classifier, nicht analysierbar kodierter Inhalt | L7 | sperren (§03 Detektion) | 403 POLICY_BLOCKED | `request.completed` blocked_input | nein |
| F12 | Policy-Entscheid BLOCK | L7 | sperren, Kategorien ohne Rohwerte | 403 POLICY_BLOCKED | `request.completed` blocked_input mit `category_counts` | nein |
| F13 | Offset-Mapping-Fehler, Platzhalterkollision nicht auflösbar | L8 | sperren (§03 Detektion, Transformation) | 403 POLICY_BLOCKED | `request.completed` blocked_input | nein |
| F14 | Egress-Recheck findet Resttreffer | L8 | sperren; zusätzlich Alarm, da Hinweis auf Transformationsfehler | 403 POLICY_BLOCKED | `request.completed` blocked_input, Grund recheck | nein |
| F15 | Route oder Provider seit L5 deaktiviert; `egress.authorized` nicht schreibbar | L9 | blockieren | 503 POLICY_UNAVAILABLE bzw. AUDIT_UNAVAILABLE (V) | `request.completed` failed_pre_egress, best effort | nein |
| F16 | Restbudget kleiner als Mindestbudget für Provider plus Reserve | L9 | vor Egress abbrechen (7.5) | 503 SERVICE_UNAVAILABLE (V), `Retry-After` | `request.completed` failed_pre_egress | nein |
| F17 | DNS-, Connect- oder TLS-Fehler vor Sendebeginn | L10 | höchstens eine Wiederholung im Budget (§06), dann Fehler | 502 PROVIDER_ERROR | `request.completed` failed_pre_egress, Grund provider_unreachable | nein |
| F18 | Provider-Timeout nach Sendebeginn | L10 | kein Retry, keine Ausweichroute (T10) | 504 PROVIDER_TIMEOUT | `request.completed` failed_post_egress | ja |
| F19 | Provider antwortet 4xx, 429, 5xx oder mit Redirect | L10 | kein Rohfehler, Redirect wird nicht gefolgt | 502 PROVIDER_ERROR | `request.completed` failed_post_egress | ja |
| F20 | Antwort ungültig: kein JSON, Schema, Toolcall, zu gross, mehrere Choices | L11 | sperren (§03 Output, T04) | 502 PROVIDER_ERROR | `request.completed` failed_post_egress | ja |
| F21 | Output-Filter nicht verfügbar oder Resultat ungültig | L11 | Antwort sperren (§03 Fail closed) | 503 PRIVACY_UNAVAILABLE | `request.completed` failed_post_egress | ja |
| F22 | Antwort enthält neue sensible Daten | L11 | gemäss `output_mode`: redigieren oder sperren | 200 (redigiert) oder OUTPUT_BLOCKED (V), HTTP-Code durch Track api | `request.completed` released bzw. blocked_output | ja |
| F23 | Audit-Abschluss nicht schreibbar | L12 | Antwort nicht freigeben, Alarm (§04, T14) | 503 AUDIT_UNAVAILABLE (V) | `egress.authorized` bleibt; später `request.incomplete` | ja |
| F24 | Client trennt Verbindung | vor L9 / ab L10 | abbrechen; Abschluss abgeschirmt schreiben | keine Antwort zustellbar | `request.completed` aborted_pre_egress bzw. aborted_post_egress | nein / ja |
| F25 | Prozessabsturz, OOM-Kill | beliebig | keine Antwort; Reconciler | Verbindungsabbruch (Ingress meldet 502) | `request.incomplete` durch Reconciler | gemäss `egress.authorized` |
| F26 | Unerwartete Ausnahme (Programmfehler) | beliebig | fail closed; Log nur Ausnahmetyp und Codeort | 500 INTERNAL_ERROR (V) | `request.completed` failed_pre_egress bzw. failed_post_egress | je nach Stufe |
| F27 | Gesamt-Deadline überschritten | L7 / L10 / L11 | Stufe abbrechen | 503 PRIVACY_UNAVAILABLE / 504 PROVIDER_TIMEOUT / 503 PRIVACY_UNAVAILABLE | wie F09 / F18 / F21 | nein / ja / ja |

Die Matrix wird als parametrisierter Integrationstest gegen Fake Provider und skriptbaren Classifier umgesetzt und deckt T03, T04, T10, T14 und T16 (§10) ab; je Zeile wird am Fake Provider geprüft, ob eine Verbindung einging.

## 6. Modulschnitt und Paketstruktur

### 6.1 Struktur (Monorepo gemäss §12, ergänzt)

```
apps/
  gateway/src/gateway/
    bootstrap/      # create_app(role), wiring, startup self-checks
    api/            # data/, control/, bff/, errors.py, parsing.py
    application/    # data/ (chat, preview), control/ (policies, keys, routes, audit)
    domain/         # Principal, TenantContext, PolicySnapshot, ErrorCode, receipts, ports
    adapters/       # persistence/, providers/, classifier/, secrets/, counters/, oidc/
    platform/       # config/, observability/, deadline.py
    jobs/           # reconciler, retention, deletion
  web/              # Vite SPA (React, TypeScript), no server code
packages/
  privacy/src/gw_privacy/
    types.py        # SensitiveText, Span, Detection, EntityType, Action
    ports.py        # LocalClassifier, ClassifierResponse, ClassificationContext
    normalize/  rules/  classifier_contract/  policy/  resolve/
    transform/  egress/  output/  pipeline.py
  inference/src/gw_inference/   # ollama.py, openai_compatible.py
  contracts/        # openapi.yaml (source of truth), generated TypeScript client
tools/fake_provider/            # test double, never part of a production image
infra/  migrations/  spikes/
tests/{unit,integration,e2e,security,architecture,fixtures}/
docs/{adr,architecture,runbooks,privacy}/
```

Abweichungen von §12 **[V]**: (a) `packages/inference` trennt die httpx-basierten Classifier-Adapter vom reinen Kern und macht sie für Benchmarks ohne Gateway nutzbar; (b) `tests/architecture` enthält die Fitnesstests; (c) Unit-Tests des Kerns liegen beim Paket (`packages/privacy/tests`), damit es eigenständig prüfbar bleibt; (d) Policy-**Auswertung** liegt in `gw_privacy`, Policy-**Verwaltung** (Versionen, Freigabe, Aktivierung) in `gateway.application.control`. Paketnamen sind Vorschläge.

### 6.2 Verantwortlichkeiten und Ports

| Modul | Verantwortung | Darf nicht |
|---|---|---|
| `gw_privacy` | Normalisierung mit Offset-Mapping, Rule Scanner, Validierung des Modellresultats, Vereinigung, Policy-Auswertung, Transformation, Egress-Recheck, Output-Filter | Netz, DB, Dateien, Logging, Uhrzeit oder Zufall ausser über Parameter |
| `gw_inference` | HTTP-Aufruf des Inferenzservers, Übergabe des Rohresultats samt Abschlussgrund und Modell-Digest | Resultate interpretieren oder «reparieren» |
| `gateway.domain` | Fachtypen, Fehlercodes, Belege, Port-Protokolle | Frameworks importieren |
| `gateway.application.data` | Orchestrierung L5 bis L12, Deadline, Fehlerabbildung auf `GatewayError` | HTTP-, SQL- oder httpx-Details kennen |
| `gateway.application.control` | Policy-, Schlüssel-, Routenverwaltung, Audit-Abfrage | Classifier oder Provider aufrufen |
| `gateway.adapters.*` | Implementierung der Ports | Fachentscheide treffen |
| `gateway.api.*` | HTTP-Bindung, striktes Parsing, Fehlervertrag, Header | Geschäftslogik |
| `gateway.platform` | Konfiguration, sicheres Logging, Metriken, Tracing, Deadline | Fachtypen kennen |

Ports (Signaturen illustrativ, Bezeichner englisch):

| Port | Definiert in | Kernoperationen | Adapter |
|---|---|---|---|
| `LocalClassifier` | `gw_privacy.ports` | `classify(text: SensitiveText, context: ClassificationContext) -> ClassifierResponse` | Ollama, OpenAI-kompatibel (`gw_inference`), skriptbarer Test-Classifier |
| `PolicySnapshotPort` | `gateway.domain` | `load(tenant, model_alias) -> PolicySnapshot` | PostgreSQL |
| `AuditPort` | `gateway.domain` | `start(ctx, snapshot) -> AuditStartReceipt`; `authorize_egress(start, summary) -> EgressAuthorization`; `complete(start, outcome) -> AuditCompletionReceipt`; `reject(ctx, reason)` | PostgreSQL (eigene Schreibrolle) |
| `ProviderPort` | `gateway.domain` | `complete(payload: ApprovedEgressPayload, auth: EgressAuthorization, deadline) -> ProviderRawResponse` | OpenAI-kompatibel mit Profil extern oder lokal; Fake Provider |
| `SecretPort` | `gateway.domain` | `get_provider_credential(secret_ref) -> SecretValue` | Secret Store, Datei-Mount |
| `CounterPort` | `gateway.domain` | `admit(tenant, actor, estimate) -> AdmissionLease`; `settle(lease, usage)` | PostgreSQL, optional Valkey, In-Memory für Tests |
| `IdentityPort` | `gateway.domain` | `authenticate_api_key(presented) -> Principal`; `resolve_session(session_id) -> Principal` | PostgreSQL, OIDC |

**Typisierte Belege [V]:** `ApprovedEgressPayload` kann nur in `gw_privacy.egress` entstehen, `EgressAuthorization` und `AuditCompletionReceipt` nur im Audit-Adapter, `ReleasableResponse` nur in `gw_privacy.output`. Der Provider-Adapter und der Antwort-Serialisierer verlangen diese Typen als Parameter. Damit ist ein Code-Pfad «Provider ohne Recheck» oder «Antwort ohne Audit-Abschluss» ein Typfehler (mypy strict) und zusätzlich durch einen Fitnesstest abgedeckt. Dies ist eine Entwicklungs-Leitplanke, keine Sicherheitsgrenze gegen böswilligen Code.

**Zuschnitt des Detector-Ports (AE-21):** Die Spec lässt den Port ein `DetectionResult` liefern (§03). Empfohlen wird, dass der Adapter nur `ClassifierResponse` (Roh-JSON als `SensitiveText`, Abschlussgrund, Modell-Digest, Prompt-/Schema-Version) zurückgibt und `gw_privacy.classifier_contract` daraus ein validiertes Resultat oder eine Ablehnung mit Grundcode macht. So bleibt die Wahl zwischen Offsets und Zitat-Auflösung (H4) eine Eigenschaft des Kerns und des gepinnten Classifier-Profils, nicht des Adapters.

**Segmente statt Nachrichten:** Die Pipeline arbeitet auf `TextSegment(source_ref, text)`. Im MVP ist `source_ref` der Nachrichtenindex; spätere Quellen (Dateiseiten, Tool-Argumente) nutzen denselben Vertrag (Abschnitt 10).

### 6.3 Importregeln und ihre Durchsetzung

Durchsetzung mit import-linter (Vertragstypen `forbidden`, `layers`, `independence`, `protected`; externe Pakete nur auf Wurzelebene verbietbar und nur mit `include_external_packages`; mehrere Wurzelpakete via `root_packages` — Quelle siehe Abschnitt 12).

| ID | Regel | Vertragstyp |
|---|---|---|
| IR-01 | `gw_privacy` importiert weder `gateway` noch `gw_inference` noch `httpx`, `sqlalchemy`, `asyncpg`, `psycopg`, `fastapi`, `starlette`, `redis`, `valkey`, `structlog`, `opentelemetry` | forbidden |
| IR-02 | `gw_privacy` importiert keine I/O-Module der Standardbibliothek (`socket`, `http`, `urllib`, `subprocess`, `logging`, `sqlite3`) | forbidden (Wirksamkeit für Standardbibliothek im Spike prüfen) |
| IR-03 | `gw_inference` importiert weder `gateway` noch `sqlalchemy`, `fastapi` | forbidden |
| IR-04 | Schichten in `gateway`: `bootstrap` über `api`, `jobs`, `adapters` (untereinander unabhängig) über `application` über `domain` über `platform` | layers |
| IR-05 | `gateway.adapters` importiert `gateway.application` nicht (Ports liegen in `domain`) | forbidden |
| IR-06 | `gateway.api.data` und `gateway.api.control` sind voneinander unabhängig; ebenso `application.data` und `application.control` | independence |
| IR-07 | `gateway.api.control`, `gateway.application.control` und `gateway.jobs` importieren weder `gateway.adapters.providers` noch `gateway.adapters.classifier` noch `gw_inference` | forbidden |
| IR-08 | `httpx` nur in `gateway.adapters.{providers,classifier,oidc,secrets}` und `gw_inference`; `sqlalchemy` nur in `gateway.adapters.{persistence,counters}` | forbidden |
| IR-09 | `logging`, `structlog`, `opentelemetry` nur in `gateway.platform.observability` | forbidden, zusätzlich Ruff `banned-api` |

Beispiel (Auszug `pyproject.toml`):

```toml
[tool.importlinter]
root_packages = ["gateway", "gw_privacy", "gw_inference"]
include_external_packages = true

[[tool.importlinter.contracts]]
name = "IR-01 privacy core is pure"
type = "forbidden"
source_modules = ["gw_privacy"]
forbidden_modules = ["gateway", "gw_inference", "httpx", "sqlalchemy", "fastapi", "structlog", "opentelemetry"]

[[tool.importlinter.contracts]]
name = "IR-04 gateway layers"
type = "layers"
layers = ["gateway.bootstrap", "gateway.api | gateway.jobs | gateway.adapters", "gateway.application", "gateway.domain", "gateway.platform"]
```

import-linter prüft statische Importe, keine Aufrufe und keine dynamischen Importe. Ergänzend deshalb **Fitnesstests** in `tests/architecture` (pytest, AST-basiert): Aufrufstellen von `SensitiveText.reveal()` und `SecretValue.reveal()` nur in einer Allowlist von Modulen; Konstruktion der Beleg-Typen nur in ihren Ursprungsmodulen; kein `print`, kein `repr()`/f-String über Request-Modelle in `api` und `application`. Dazu ein **Laufzeittest**: Die Unit-Tests von `gw_privacy` laufen mit blockiertem Socket-Modul und einem Log-Handler, der bei jedem Eintrag fehlschlägt.

## 7. Querschnittskonzepte

### 7.1 Konfiguration

| Ebene | Inhalt | Quelle und Regeln |
|---|---|---|
| Statische Deployment-Konfiguration | Rolle, Endpunkt und gepinnter Digest des Classifiers, Limits, Timeouts, Egress-Proxy, Telemetrie-Ziel | Umgebungsvariablen oder gemountete Datei; typisiert, unbekannte Schlüssel verboten, unveränderlich; Validierung beim Start, sonst kein Start |
| Secrets | DB-Zugang, Pepper für API-Key-Digests (§04), Provider-Schlüssel | in der Konfiguration nur Referenzen; Werte zur Laufzeit über `SecretPort` als `SecretValue` |
| Mandantenkonfiguration | Policies, Aktivierungen, Modellrouten, Provider-Konfigurationen, Limits | PostgreSQL, versioniert, nur über Control Plane; gelangt als `PolicySnapshot` in den Request |
| Plattformvorgaben | Plattform-Minimum-Policy (§03), Regelpakete, Classifier-Prompt und -Schema | versioniert im Code, mit Digest; Teil des Release |

Grundsätze: kein Hot-Reload statischer Konfiguration (Änderung = neues Deployment); **es existieren keine Schalter**, die Recheck, Output-Filter, Audit oder Fail-closed deaktivieren oder Bodies loggen (§08 «keine Fail-open-Option»). Startup-Selbstprüfung der Rolle `data`: Debug-Modus aus, Core-Dump-Limit des Prozesses auf null gesetzt (ergänzt die Host-Massnahme aus §02 Schritt 8), Modell-Digest des Inferenzservers stimmt mit der Konfiguration überein; sonst bleibt Readiness negativ.

### 7.2 Fehlerbehandlung und Error-Taxonomie

Interne Fehler sind Unterklassen von `GatewayError` und tragen ausschliesslich aufzählbare Werte: `code`, `http_status`, `audit_status`, `egress_state` (`none`, `authorized`, `attempted`), `reason_code`. **Fehlerobjekte nehmen keine Freitext-Argumente an**; damit kann kein Rohtext über Ausnahmetexte in Logs oder Antworten gelangen.

| Klasse | Externer Code (§06, V = Vorschlag) | HTTP | Client-Retry sinnvoll |
|---|---|---|---|
| `RequestRejected` | INVALID_REQUEST, PAYLOAD_TOO_LARGE | 400, 413 | nein |
| `AuthenticationFailed`, `AuthorizationDenied` | UNAUTHENTICATED, FORBIDDEN, NOT_FOUND | 401, 403, 404 | nein |
| `AdmissionDenied` | RATE_LIMITED | 429 | ja, nach `Retry-After` |
| `PolicyBlocked` | POLICY_BLOCKED | 403 | nein |
| `OutputBlocked` | OUTPUT_BLOCKED (V) | durch Track api | nein (Kosten bereits entstanden) |
| `PrivacyUnavailable` | PRIVACY_UNAVAILABLE | 503 | ja, begrenzt |
| `PolicyUnavailable`, `AuditUnavailable`, `Overloaded` | POLICY_UNAVAILABLE, AUDIT_UNAVAILABLE, SERVICE_UNAVAILABLE (V) | 503 | ja, begrenzt |
| `ProviderFailed`, `ProviderTimedOut` | PROVIDER_ERROR, PROVIDER_TIMEOUT | 502, 504 | nur bewusst (Doppelverrechnung möglich, §06) |
| `InternalError` | INTERNAL_ERROR (V) | 500 | nein |

Regeln: (1) Ein zentraler Handler bildet `GatewayError` auf den Fehlervertrag ab; jede andere Ausnahme wird zu `InternalError` und führt zur Sperre. (2) Die Standard-Validierungsantwort des Frameworks wird ersetzt: kein Echo der Eingabe, Pydantic mit `hide_input_in_errors`. (3) Provider-Fehlertexte werden nie weitergereicht (§06). (4) **[V]** Der Fehlerkörper erhält ein Feld, das dem Client sagt, ob der Provider kontaktiert wurde (`egress_state`), damit er Wiederholungen und mögliche Doppelverrechnung beurteilen kann.

### 7.3 Sensitive Strings im Speicher

Zwei Wrapper-Typen: `SensitiveText` (Rohtext, Modellresultate, transformierter Text vor Freigabe, Treffertexte) und `SecretValue` (Schlüssel, Pepper).

```python
class SensitiveText:
    """Raw or model-derived text. Never logged, formatted or serialized implicitly."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        self._value = value

    def reveal(self) -> str:  # call sites are restricted by an architecture test
        return self._value

    def __len__(self) -> int:
        return len(self._value)

    def __repr__(self) -> str:
        return "SensitiveText(<redacted>)"

    __str__ = __repr__

    def __format__(self, format_spec: str) -> str:
        return "SensitiveText(<redacted>)"

    def __reduce__(self) -> NoReturn:
        raise TypeError("SensitiveText must not be pickled")
```

Regeln: Request-Modelle typisieren alle texttragenden Felder als `SensitiveText` (eigener Pydantic-Typ ohne Standard-Serialisierung); kein wertbasierter `__hash__` (keine Prompt-Hashes, §04); keine Übergabe an Prozess-Pools, Caches oder Queues (durch `__reduce__` verhindert); Lebensdauer höchstens ein Request. Grenzen, offen benannt: Der Wrapper verhindert **versehentliche** Offenlegung, er ist kein Speicherschutz. Python-Strings sind unveränderlich und werden nicht überschrieben; physisches Zeroing ist nicht garantiert (§02 Schritt 8). Swap und Core Dumps bleiben Sache der Infrastruktur.

### 7.4 Technische Durchsetzung des Logging-Verbots

Verteidigung in sechs Lagen (§02 Schritt 1, §04 Audit und Fehler, §08 Beobachtbarkeit, T08):

1. **Schnittstelle:** Es gibt nur `observability.event(EventCode, **fields)`. Ereignisnamen sind eine Enumeration; Felder sind eine typisierte Allowlist (IDs, Zahlen, Enums, Dauer). Freie Nachrichtentexte existieren nicht. Unbekannte Felder werden verworfen und lassen Tests fehlschlagen.
2. **Statisch:** IR-09 und Ruff (`banned-api` für `logging`/`structlog`/`print` ausserhalb von `platform.observability`); Fitnesstests aus 6.3.
3. **Laufzeit-Konfiguration:** Root-Logger mit Allowlist-Formatter; Fremdbibliotheken auf WARNING; Ausnahmen werden als Typ und Codeort ausgegeben, nicht als Nachricht; Framework-Debug aus; SQLAlchemy mit `hide_parameters=True` und ohne `echo`.
4. **Typen:** `SensitiveText`/`SecretValue` maskieren sich selbst (7.3).
5. **Tracing und Metriken:** keine Auto-Instrumentierung für HTTP-Server, HTTP-Client oder DB; manuelle Spans je Stufe; ein Span-Prozessor verwirft Attribute ausserhalb der Allowlist; Ausnahmen werden nicht als Span-Ereignis aufgezeichnet; Baggage-Propagation deaktiviert; Metrik-Labels aus festen Wertemengen.
6. **Nachweis:** Canary-Harness als CI-Gate (T08, T19): Die E2E-Suite sendet eindeutige synthetische Marker in allen Textfeldern, auch auf Fehler- und Absturzpfaden, und durchsucht Prozessausgaben, exportierte Telemetrie, Datenbank-Dump, Zähler-Store und Logs des Inferenzservers. Am Fake Provider dürfen nur transformierte Inhalte ankommen.

### 7.5 Timeout-Budget über den Lifecycle

Jeder Request erhält bei L2 eine **Gesamt-Deadline**; jede Stufe bekommt `min(Stufenlimit, Restzeit − Reserve)`. Alle Werte sind konfigurierbare Startwerte **[A]**; das Ziel «p95 ≤ 5 s für die lokale Privacy-Prüfung bei 2 KiB» stammt aus §08 und ist zu messen.

| Stufe | Startwert [A] | Bemerkung |
|---|---|---|
| L1 Lesen von Header und Body | 10 s | Schutz gegen langsame Clients |
| L2 bis L6 zusammen | 2 s, je DB-Operation 1 s | Pool-Wartezeit zählt mit |
| L7 und L8 inkl. Wartezeit auf Classifier | 20 s hart | Ziel p95 ≤ 5 s bei 2 KiB (§08) |
| L9 Egress-Gate | 1 s | |
| L10 Provider | Connect 5 s; gesamt min(60 s, Restzeit − Reserve) | Reserve = Budget L11 + L12 |
| L11 Output-Filter | 15 s | vor L10 reserviert, Vorrang in der Classifier-Warteschlange |
| L12 Audit-Abschluss | 3 s inkl. höchstens zwei Wiederholungen | abgeschirmt gegen Abbruch |
| Gesamt-Deadline | 100 s | Ingress-Timeout darüber (110 s) |

Regel «nicht senden, was nicht mehr geprüft werden kann»: Reicht die Restzeit vor L10 nicht für ein Mindest-Providerbudget plus Reserve, wird vor dem Egress abgebrochen (F16). So entstehen keine bezahlten Antworten, die wegen Zeitmangels verworfen werden müssen.

### 7.6 Nebenläufigkeit, Backpressure und Lastabwurf

Engpass ist der Classifier (§08 Local AI Deployment: Parallelität deckeln, bounded queue, Timeouts). Pro Request fallen bis zu drei Inferenzläufe an: Eingabe, optional Recheck, Ausgabe (GAP-ARCH-03).

| Ebene | Mechanismus | Reaktion bei Überschreitung |
|---|---|---|
| Ingress | Verbindungs- und Ratenlimit vor Authentisierung | Ablehnung am Ingress |
| Tenant | Rate-, Concurrency- und Budgetlimit über `CounterPort` (atomar, T11) | 429 mit `Retry-After` |
| Prozess | Obergrenze gleichzeitiger Requests | 503 mit `Retry-After` |
| Classifier | begrenzte Parallelität plus begrenzte Warteschlange mit maximaler Wartezeit; **zwei Prioritätsklassen**: Output-Prüfung vor neuer Eingabeprüfung; Tenant-Obergrenze unterhalb der Gesamtkapazität | 503 PRIVACY_UNAVAILABLE, nie Ausweichroute |
| Provider | Concurrency-Limit je Route, Circuit Breaker je Prozess (§04 DoS/Kosten) | 502, kein Routenwechsel |
| Datenbank | begrenzte Pools je DB-Rolle, kurze Akquisitionsfrist | 503 |

Begründung der Priorität **[V]**: Ein Request in L11 hat Providerkosten bereits verursacht; ihn wegen Überlast zu verwerfen ist teurer, als einen neuen Request früh abzuweisen.

Nebenläufigkeitsregeln: (1) asynchrone Ein-Thread-Schleife je Worker-Prozess, mehrere Worker je Instanz; (2) **keine DB-Transaktion über Inferenz- oder Provider-Aufrufe**, der Tenant-Kontext wird je Transaktion gesetzt (§05 `SET LOCAL`); (3) strukturierte Nebenläufigkeit: scheitert ein Segment, werden alle übrigen abgebrochen und der Request gesperrt; (4) Platzhalter werden nach Textposition vergeben, nie nach Ankunftsreihenfolge asynchroner Resultate; (5) Request-Kontext nur in Task-lokalen Kontextvariablen, kein veränderlicher globaler Zustand ausser Semaphoren, Circuit Breakern und Verbindungspools; (6) CPU-lastige Schritte (Regex-Scan über bis zu 64 KiB) werden gemessen: Die Dauer pro Request und die Verzögerung der Ereignisschleife sind Stufenmetriken; Regex-Muster unterliegen Laufzeittests mit adversarialen Eingaben (RISK-ARCH-06).

### 7.7 Idempotenz

- `POST /v1/chat/completions` ist nicht idempotent; jeder Aufruf erhält eine neue serverseitige `request_id` (§06). Kein Response-Cache, kein Idempotency-Key im MVP (§06); Client-Wiederholungen können doppelt verrechnet werden und sind zu dokumentieren.
- Wiederholung durch das Gateway nur bei eindeutig nicht gesendeten Requests (Fehler vor Sendebeginn, F17), höchstens einmal und innerhalb des Budgets; nach Sendebeginn nie (§06).
- Classifier-Aufrufe sind zustandslos (§03: keine Chat-Historie zwischen Requests); eine Wiederholung ist nur bei Verbindungsfehlern zulässig, nicht bei Timeouts (sonst Lastverstärkung).
- Audit-Schreibvorgänge und `CounterPort.settle` sind über eindeutige Schlüssel idempotent. Reservationen (Budget, Concurrency) sind Leases mit Ablaufzeit, damit abgestürzte Prozesse nichts dauerhaft blockieren.
- Control-Plane-Mutationen: optimistische Nebenläufigkeit über Version/`If-Match` (§06).

### 7.8 Konsistenz der Policy-Version pro Request

`PolicySnapshot` ist ein unveränderliches Objekt mit: `tenant_id`, `policy_id`, Version und Digest der Tenant-Policy, Version des Plattform-Minimums, kompilierte Regeln, aufgelöste Modellroute (Route, Provider-Konfiguration, Endpunkt- und Secret-Referenz, Datenklassenlimit, Freigabestatus), Classifier-Profil (Modell-Digest, Prompt-, Schema-, Regelpaket-Version), Systemvorlage mit Version, wirksame Limits.

1. **Laden:** in **einer** Read-Transaktion mit konsistenter Sicht, damit Aktivierung und Route zueinander passen (§02 Schritt 3). Fehlt etwas oder passt der Digest nicht: blockieren (F07).
2. **Verwenden:** Der Snapshot wird als Parameter durch L6 bis L12 gereicht; Output-Filter, Header `X-Policy-Version` und alle drei Audit-Ereignisse verwenden dieselbe `policy_id` (T09).
3. **Aktivierung während laufender Requests:** Laufende Requests enden mit ihrem Snapshot (höchstens bis zur Gesamt-Deadline); neue Requests sehen die neue Aktivierung sofort, weil pro Request geladen wird.
4. **Not-Abschaltung:** Das Egress-Gate (L9) prüft in derselben Transaktion, in der `egress.authorized` geschrieben wird, ob Route und Provider-Konfiguration noch aktiv sind (§02 Schritt 6 «aktiv prüfen»; Runbook «Provider deaktivieren», §08). Eine Deaktivierung wirkt damit auf alle Requests, die L9 noch nicht passiert haben.
5. **Caching:** Zwischengespeichert wird nur das Kompilat einer Policy, adressiert über ihren Digest (unveränderlich, also gefahrlos). Die Zuordnung «welche Version ist aktiv» wird nie mit Ablaufzeit gecacht.

### 7.9 Zustandslosigkeit

Erlaubter prozesslokaler Zustand (nie Prompt-Daten): Policy-Kompilate nach Digest, Signaturschlüssel des IdP, Provider-Secrets mit kurzer Lebensdauer, Verbindungspools, Circuit Breaker, Semaphoren. Verboten: jede Zwischenspeicherung von Klassifizierungs- oder Transformationsergebnissen über Requests hinweg (T18), Sitzungszustand im Prozess, Sticky Sessions. Browser-Sitzungen des Webchats liegen serverseitig in PostgreSQL (Abschnitt 8, H5). API-Key-Prüfung ohne Cache, damit ein Widerruf für neue Requests sofort wirkt (§04).

## 8. Bewertung der Arbeitshypothesen H1 bis H8

| Hyp. | Urteil | Begründung aus Architektursicht |
|---|---|---|
| H1 Backend-Stack | BA | Stack trägt die Zielarchitektur. Auflagen: (a) Basisversionen aktualisieren: Python 3.12 und 3.13 erhalten nur noch Sicherheitskorrekturen; PostgreSQL 19 ist aktuell (19.0), 18 liegt bei 18.7 (Abschnitt 12) → ADR-021; (b) FastAPI ist weiterhin eine 0.x-Version: strikt pinnen, Framework-Defaults für Parsing und Fehler ersetzen; (c) Treiberwahl: `psycopg` steht unter LGPL-3.0-only, `asyncpg` unter Apache-2.0 → Lizenzprüfung durch den Supply-Chain-Track, relevant für On-Prem-Auslieferung; (d) import-linter in die Werkzeugliste aufnehmen. |
| H2 Monorepo | BA | Bestätigt mit den Ergänzungen aus 6.1 (`packages/inference`, `tests/architecture`, `tools/fake_provider`, `spikes/`). Als uv-Workspace abbildbar. |
| H3 Privacy Engine als reine Bibliothek | BA | Zentral für Testbarkeit (CI ohne GPU mit skriptbarem Classifier) und für die spätere Wiederverwendung (Abschnitt 10). Auflagen: Port liefert Rohresultat (AE-21); Reinheit als CI-Gate (IR-01, IR-02, Laufzeittest); Beleg-Typen entstehen im Kern. |
| H4 Zitat statt Offsets | BA | Architektur ist neutral: Die Auflösungsstrategie gehört zum versionierten Classifier-Profil im Kern. Auflage: Bei mehrdeutigem Zitat konservativ behandeln (alle Vorkommen markieren oder sperren); Entscheid nach Messung durch Track local-ai (ADR-010). |
| H5 Vite-SPA + BFF im Gateway | B (mit Auflagen) | Siehe unten. |
| H6 Redis-kompatibler Zähler-Dienst | Ä | Siehe unten. |
| H7 Direkte Adapter, kein LiteLLM | B | Der MVP braucht ein einziges Wire-Format (OpenAI-kompatibel, ohne Streaming und Tools). Ein Adapter mit zwei Profilen; httpx mit explizit gesetzten Werten: `follow_redirects=False` (Standard), `trust_env=False` (Standard ist `True`, würde Proxy-Umgebungsvariablen übernehmen), explizite Timeouts; Proxy nur ausdrücklich konfiguriert. |
| H8 Prozess | BA | Auflagen: Importverträge, Fitnesstests und Canary-Harness sind Merge-Gates; Pflicht-Review durch Security für `packages/privacy`, `gateway/adapters/providers` und `gateway/platform/observability`. |

**H5 im Detail.** Eine Next.js-Lösung mit Server-Routen wäre eine zweite Server-Laufzeit, die Chat-Anfragen entgegennimmt: zweiter Ort mit Rohtext, zweite Logging- und Telemetrie-Disziplin, zweite serverseitige Lieferkette, zweite Session-Implementierung. Die Spec deutet das Risiko selbst an («Next.js ohne persistente Chat-Serverlogs», §02). Serverseitiges Rendern bringt für eine authentisierte Anwendung keinen Nutzen. Die Vite-SPA wird statisch ausgeliefert, auch offline und On-Prem (§08 Variante B). Auflagen:

1. Cookie-Authentisierung wird **nur** auf `/bff/*` akzeptiert, Bearer **nur** auf `/v1/*` und `/api/v1/*` (verhindert CSRF auf der API und Verwechslung der Authentisierungsarten). SPA und BFF unter derselben Origin, kein CORS.
2. Opake Session-ID im HttpOnly-Cookie, Session-Datensatz serverseitig in PostgreSQL (nicht im Zähler-Store, der laut §02 nur Zähler hält). Eine Tabelle dafür fehlt in §05 (GAP-ARCH-07, Track data).
3. Token des IdP verlassen den Server nicht (§04); Tenant-Auswahl liegt in der Session, nie in einem Header (§01 P02).
4. Login, Callback und Logout bedient die Rolle `control`; die Chat-Route des BFF die Rolle `data`. Beide rufen denselben Anwendungsdienst auf wie die Bearer-API; es gibt keinen zweiten Lifecycle.
5. Sicherheits-Header (CSP, `no-store`) setzt die Komponente, die das HTML ausliefert (Ingress), und werden mit echten Requests getestet (§07 UX Acceptance).

**H6 im Detail.** Anforderungen: atomare Limits über Instanzen hinweg (T11), Rate-, Concurrency- und Budgetgrenzen je Tenant (§01 P08, §04 DoS/Kosten). Beobachtung: Der Durchsatz ist durch die lokale Inferenz begrenzt (Sekunden pro Request, §08 Ziele), nicht durch den Zähler; pro Request werden ohnehin zwei bis drei Audit-Zeilen geschrieben. Ein zusätzlicher Dienst bringt bei dieser Last **[A]** keinen Leistungsgewinn, wohl aber einen weiteren Vertrauensbereich, eine weitere Fail-closed-Abhängigkeit für die Verfügbarkeit (§08: 99.5 %) und eine weitere Oberfläche im Canary-Scan.

| Option | Vorteile | Nachteile |
|---|---|---|
| A PostgreSQL-Adapter (empfohlen für MVP, SaaS und On-Prem) | kein Zusatzdienst, Budgets transaktional mit Usage, eine Betriebs- und Backup-Disziplin | Schreiblast und Zeilenkonflikte je Tenant bei hoher Rate; Concurrency-Leases umständlicher |
| B Valkey-Adapter | sehr schnelle atomare Operationen, Ablaufzeiten eingebaut | zusätzlicher Dienst (HA, Härtung, Überwachung), weitere Abhängigkeit im Request-Pfad |
| C In-Memory | trivial | nur korrekt bei genau einer Instanz; nur für Tests |

Empfehlung: `CounterPort` mit Adapter A als Standard; Adapter B wird aktiviert, wenn gemessen wird, dass Zähleroperationen einen relevanten Anteil der Latenz von L3 ausmachen oder die Datenbank spürbar belasten (Schwellen in ADR-012, Messung durch Track Performance). Ratenbegrenzung **vor** der Authentisierung bleibt Aufgabe des Ingress. Das Verhalten bei Ausfall des Zähler-Stores ist in der Spec nicht definiert (GAP-ARCH-09); vorgeschlagen wird fail closed (F05).

## 9. Architekturrisiken

| ID | Risiko | Stufe | Massnahme |
|---|---|---|---|
| RISK-ARCH-01 | Ein Prozess vereint Rohtext, Provider-Secrets, Egress und Admin-Funktionen (grosser Schadensradius) | hoch | Prozessrollen, DB-Rollen je Rolle, Egress nur für `data` über Proxy, IR-07 |
| RISK-ARCH-02 | Bis zu drei Inferenzläufe pro Request gefährden Latenzziel und Durchsatz | hoch | Recheck-Umfang entscheiden (ADR-018), Prioritätsklassen, Benchmark als Gate, Limits an Messwerte koppeln |
| RISK-ARCH-03 | Rohtext gelangt über Fehlerpfade oder Fremdbibliotheken in Logs, Traces oder Antworten | hoch | sechs Lagen aus 7.4, Fehlerobjekte ohne Freitext, Canary-Gate |
| RISK-ARCH-04 | Audit als harte Abhängigkeit: DB-Ausfall stoppt die Data Plane; Abschlussfehler nach Versand verursacht bezahlte, zurückgehaltene Antworten | mittel | bewusst akzeptiert (§04); DB-Verfügbarkeit (Track infra), Wiederholung im Budget, Reconciler, Alarm |
| RISK-ARCH-05 | Uneinheitliche Policy-Sicht zwischen Instanzen oder innerhalb eines Requests | mittel | Snapshot pro Request, kein Zeit-Cache, Egress-Gate (7.8), T09 mit parallelen Requests |
| RISK-ARCH-06 | Blockierte Ereignisschleife durch CPU-lastige Regeln; Regex mit katastrophalem Laufzeitverhalten | mittel | Musterdisziplin, Laufzeittests mit adversarialen Eingaben, mehrere Worker, Stufenmetrik, Option Prozess-Auslagerung per ADR |
| RISK-ARCH-07 | Ein Tenant belegt die Classifier-Kapazität (Noisy Neighbour) | mittel | Tenant-Obergrenzen, begrenzte Warteschlange, Lasttest T11 mit mehreren Tenants |
| RISK-ARCH-08 | Verwaiste Requests nach Absturz oder Abbruch | mittel | abgeschirmter Abschluss, Reconciler, Alarm bei `egress.authorized` ohne Abschluss |
| RISK-ARCH-09 | Erosion der Modulgrenzen unter Zeitdruck | mittel | Importverträge und Fitnesstests als Merge-Gate ab dem ersten Commit |
| RISK-ARCH-10 | Mehrturn-Chat: Platzhalter früherer Antworten kollidieren mit der Neutralisierungsregel | mittel | GAP-ARCH-04, ADR-019 vor UI-01 |
| RISK-ARCH-11 | 64 KiB Payload übersteigt Kontext und Latenzbudget des Classifiers; hohe Sperrquote | mittel | Segmentierung oder Limitsenkung (GAP-ARCH-05, ADR-020) |
| RISK-ARCH-12 | Abhängigkeit von einem Framework in 0.x-Version ohne Stabilitätszusage der Schnittstellen **[A]** | niedrig | Lockfile mit Hashes, fester Update-Rhythmus, Vertragstests gegen OpenAPI |
| RISK-ARCH-13 | Speicherresiduen von Rohtext im Python-Prozess | mittel | Lebensdauer minimieren, kein Cache, Core Dumps und Swap aus (§02), als Restrisiko dokumentieren |
| RISK-ARCH-14 | BFF vergrössert die Angriffsfläche des Gateways (Cookie, CSRF) | mittel | getrennte Router, Cookie nur auf `/bff/*`, gleiche Origin, Rollenmatrix-Tests (T06) |
| RISK-ARCH-15 | Unklarer Providerzustand nach Timeout führt zu Doppelverrechnung | niedrig | keine automatischen Retries, `egress_state` im Fehler, Kundendokumentation (§06) |

## 10. Evolutionspfad

### 10.1 Woran gemessen wird, ob der Monolith aufgeteilt werden muss

Ab dem ersten vertikalen Slice werden erhoben: Latenz-Histogramm je Stufe L1 bis L12, Verzögerung der Ereignisschleife, Wartezeit und Auslastung der Classifier-Warteschlange, laufende Requests, Pool-Wartezeit, Audit-Schreiblatenz, CPU und Speicher je Worker. Schwellen sind Startwerte **[A]** und werden nach den ersten Lasttests in ADR-001 fixiert.

| Auslöser (Messgrösse) | Erste Reaktion | Aufteilung erst, wenn |
|---|---|---|
| Verzögerung der Ereignisschleife p95 über 50 ms oder CPU je Worker dauerhaft über 70 %, während der Classifier nicht ausgelastet ist | mehr Worker oder Instanzen der Rolle `data` | CPU-Anteil der Privacy-Stufen dauerhaft über der Hälfte liegt und die Skalierung von `data` unwirtschaftlich wird → Privacy Engine als eigener Dienst |
| Classifier-Warteschlange regelmässig voll, Wartezeit p95 über 2 s | Kapazität des Inferenzdienstes erhöhen (bereits getrennt) | keine Aufteilung des Monolithen nötig |
| Sicherheitsprüfung oder Kunde verlangt, dass nur eine minimale Komponente Internet-Egress hat | Egress-Proxy mit Allowlist (bereits vorgesehen) | Auflage bleibt bestehen → Provider-Router als eigener kleiner Dienst |
| Audit-Schreiblatenz p95 über 100 ms oder Schreibkonflikte | Indizes, Partitionierung (§05) | synchrone Start- und Freigabe-Ereignisse bleiben; nur Abschluss-Anreicherung asynchron |
| Unterschiedliche Release-Takte oder Zonen für Admin und Datenpfad | Profil `split` (bereits vorhanden) | keine Code-Aufteilung nötig |
| Zweiter Nutzer der Privacy Engine mit anderer Laufzeit (Datei-Pipeline, MCP-Gateway) | Bibliothek einbinden | zwei oder mehr Dienste dieselbe Engine mit unabhängiger Skalierung brauchen |
| Mehr als zwei Teams mit unabhängigen Releases | Verantwortlichkeiten je Paket | Koordinationsaufwand messbar bremst |

Weil `gw_privacy` rein ist und alle Infrastruktur hinter Ports liegt, besteht eine spätere Auslagerung aus einer dünnen Dienst-Hülle um bestehende Schnittstellen.

### 10.2 Anschlussfähigkeit der Later-Features (§01 P11, §11 Nach MVP)

| Feature | Anschluss an die MVP-Architektur | Was neu entsteht (eigener ADR, eigenes Threat Model) |
|---|---|---|
| Dateien/OCR (R1.2) | Extrahierter Text wird als `TextSegment` mit anderem `source_ref` in dieselbe Pipeline gegeben; Segmentierung langer Texte ist dann bereits vorhanden | **Eigener, isolierter Worker-Dienst** für Parser und OCR (nie im `data`-Prozess); asynchrones Job-Modell; flüchtige Ablage der Rohdateien steht im Spannungsfeld zu «kein persistenter Speicher» |
| Reversible Mappings (R2) | Die Zuordnungstabelle Platzhalter → Original existiert im MVP als explizites, nicht serialisierbares In-Memory-Objekt und wird am Request-Ende verworfen; Platzhalter-Grammatik ist versioniert; Output-Filter kennt die vergebenen Platzhalter | `MappingVaultPort` und ein Schritt «Reidentifikation» nach L11; Vault als eigener Vertrauensbereich mit Actor-/Session-Bindung; Zustand widerspricht der heutigen Zustandslosigkeit und braucht ein Sitzungskonzept |
| MCP/Agentenkontrolle (R3) | Wiederverwendung von `gw_privacy` (DLP auf Tool-Ein- und Ausgaben), `IdentityPort`, `PolicySnapshotPort`, `AuditPort` | **Eigener Data-Plane-Dienst**: Tools, Nebenwirkungen, mehrstufige Abläufe und Streaming passen nicht zum Lifecycle «vollständig puffern»; Policy-Schema braucht Tool-Allowlists (Schema ist versioniert, §03 `version: 1`) |
| Streaming | Output-Filter-Schnittstelle arbeitet im MVP auf vollständigem Text | fensterbasierte Prüfung mit Rückhaltepuffer; neuer ADR |
| SAML/SCIM, weitere Provider, Italienisch | weitere Adapter hinter `IdentityPort` bzw. `ProviderPort`; Regelpakete und Classifier-Profil | je Provider-Format ein Adapter; keine Strukturänderung |

## 11. ADR-Liste

ADR-001 bis ADR-008 stammen aus Master v0.2 §02. Nummern ab 009 sind Vorschläge dieses Tracks; die endgültige Vergabe erfolgt bei der Integration aller Tracks.

| ADR | Kernfrage | Optionen (Empfehlung zuerst) |
|---|---|---|
| ADR-001 | Wie wird das System geschnitten und wann aufgeteilt? | (a) modularer Monolith, ein Image, Rollen `data`/`control`/`jobs`, Messkriterien aus 10.1; (b) ein Prozess ohne Rollen; (c) getrennte Dienste von Beginn an |
| ADR-002 | Welcher IdP, welches Session-Modell? | Track sec; Schnittstelle: `IdentityPort`, serverseitige Session |
| ADR-003 | Welche Inferenzadapter, welches Modell, welche Laufzeit? | Track local-ai; Schnittstelle: `LocalClassifier` liefert Rohresultat |
| ADR-004 | Hosting und Providerverträge? | Track infra; Schnittstelle: Zonen aus 4.2, Egress-Proxy |
| ADR-005 | RLS und DB-Rollen? | Track data; Schnittstelle: Rollen je Prozessrolle, kurze Transaktionen, eigene Audit-Schreibrolle |
| ADR-006 | Wie wird Auditintegrität gesichert? | Track data/sec; Schnittstelle: Append-only, Reconciler fügt nur an |
| ADR-007 | Schlüsselmanagement? | Track sec; Schnittstelle: `SecretPort`, `data` liest, `control` schreibt |
| ADR-008 | Offline-Deployment? | Track infra; Schnittstelle: Profil `all-in-one`, kein Zusatzdienst für Zähler |
| ADR-009 | Frontend und Web-Session | (a) Vite-SPA + BFF im Gateway; (b) Next.js mit eigener Server-Laufzeit; (c) SPA mit Tokens im Browser (durch §04 ausgeschlossen) |
| ADR-010 | Span-Auflösung des Classifiers | (a) Zitat + deterministische Positionsauflösung; (b) Codepoint-Offsets mit Slice-Vergleich; (c) beides, per Profil |
| ADR-011 | Provider-Anbindung | (a) ein direkter OpenAI-kompatibler Adapter mit zwei Profilen; (b) LiteLLM nach Review (§02) |
| ADR-012 | Zähler, Rate-Limits, Budgets | (a) `CounterPort`, PostgreSQL zuerst; (b) Valkey von Beginn an; (c) nur In-Memory für Einzelinstanz; inkl. Verhalten bei Ausfall |
| ADR-013 | Audit-Ereignismodell und Schreibzeitpunkte | (a) drei Ereignisse `request.started`, `egress.authorized`, `request.completed` plus Reconciler; (b) zwei Ereignisse (Start unmittelbar vor Egress) |
| ADR-014 | Policy-Snapshot und Aktivierungskonsistenz | (a) Laden pro Request, Kompilat-Cache nach Digest, Egress-Gate; (b) Cache mit Versionszähler je Tenant; (c) Cache mit Ablaufzeit (nicht empfohlen) |
| ADR-015 | Modulgrenzen und ihre Durchsetzung | (a) Pakete und Importverträge aus Abschnitt 6 mit import-linter und Fitnesstests; (b) nur Konvention und Review |
| ADR-016 | Umgang mit sensitiven Werten, Logging- und Telemetrie-Allowlist | (a) eigene Wrapper-Typen, ereignisbasiertes Logging ohne Freitext, manuelle Spans; (b) Standard-Logging mit Filtern (nicht empfohlen) |
| ADR-017 | Timeout-Budget, Backpressure, Lastabwurf | (a) Gesamt-Deadline mit Reserven, Prioritätsklassen, 429 gegenüber 503 gemäss 7.6; (b) feste Stufen-Timeouts ohne Gesamtbudget |
| ADR-018 | Umfang des Egress-Rechecks und Egress-Freigabe-Typ | (a) deterministisch (Regeln, Abwesenheit aller erkannten Originalwerte, Platzhalter-Grammatik) als Pflicht, erneute LLM-Klassifizierung per Policy zuschaltbar; (b) immer vollständige zweite Klassifizierung |
| ADR-019 | Mehrturn-Konsistenz der Platzhalter ohne Serverzustand | siehe 13, Punkt 5 |
| ADR-020 | Lange Texte: Segmentierung und Limits | (a) MVP-Limit an gemessene Classifier-Kapazität koppeln; (b) Segmentierung mit Überlappung und deterministischer Vereinigung; (c) 64 KiB beibehalten und Überlänge sperren |
| ADR-021 | Basisversionen Python und PostgreSQL | (a) Python 3.14 als Minimum (sofern alle Abhängigkeiten sie unterstützen, zu prüfen), PostgreSQL 18; (b) wie H1 (3.12, PostgreSQL 16/17) |
| ADR-022 | Zuordnung von Preview, Policy-Simulation und Verbindungstest; dedizierte Data Plane je Kunde | (a) Fähigkeits-Schnitt aus 4.4; dedizierte Data Plane als Later-Option; (b) Zuordnung nach URL-Präfix |

## 12. Geprüfte Drittprodukt-Fakten

Abruf jeweils am 14.12.2026.

| Aussage | Quelle |
|---|---|
| import-linter 2.17, BSD-2-Clause, Python ≥ 3.11; Vertragstypen Forbidden, Protected, Layers, Independence, Private modules, Acyclic siblings; `root_packages`, `include_external_packages`; externe Pakete nur auf Wurzelebene verbietbar | https://pypi.org/pypi/import-linter/json · https://import-linter.readthedocs.io/en/stable/contract_types/ |
| FastAPI 0.168.1 (MIT, Python ≥ 3.11), Starlette 1.10.0 (BSD-3-Clause), Uvicorn 0.57.0 (BSD-3-Clause) | https://pypi.org/pypi/fastapi/json (analog `starlette`, `uvicorn`) |
| Pydantic 2.14.4 (MIT); Konfigurationsoption `hide_input_in_errors` vorhanden | https://pypi.org/pypi/pydantic/json · https://docs.pydantic.dev/latest/api/config/ |
| SQLAlchemy 2.1.10 (MIT); Engine-Parameter `hide_parameters` | https://pypi.org/pypi/sqlalchemy/json · https://docs.sqlalchemy.org/en/21/core/engines.html |
| httpx 0.29.0 (BSD-3-Clause); Standardwerte `follow_redirects=False`, `trust_env=True` | https://pypi.org/pypi/httpx/json · https://www.python-httpx.org/api/ |
| asyncpg 0.32.0 (Apache-2.0); psycopg 3.3.10 (LGPL-3.0-only) | https://pypi.org/pypi/asyncpg/json · https://pypi.org/pypi/psycopg/json |
| PostgreSQL: unterstützt 15 bis 19; aktuell 19.0, ferner 18.7, 17.12, 16.16 | https://www.postgresql.org/versions.json |
| Python: 3.12 (bis 10/2028) und 3.13 (bis 10/2029) nur noch Sicherheitskorrekturen; aktive Pflege für 3.14 bis 10/2027 und 3.15 bis 10/2028 | https://endoflife.date/api/python.json |
| Valkey: aktuelle Linie 9.2 | https://endoflife.date/api/valkey.json |
| Vite 8.4.3, Next.js 16.5.1, React 19.3.1 (je MIT) | https://registry.npmjs.org/vite/latest (analog `next`, `react`) |
| uv unterstützt Workspaces (`tool.uv.workspace`); Ruff kennt `flake8-tidy-imports.banned-api` | https://docs.astral.sh/uv/concepts/projects/workspaces/ · https://docs.astral.sh/ruff/settings/ |

UNVERIFIZIERT (Modellwissen), vor Verwendung im Spike zu prüfen: Lizenz von Valkey; ob import-linter Module der Standardbibliothek als externe Pakete erfasst (IR-02); dass das Framework ohne eigene Massnahme keine Body-Grössenbegrenzung erzwingt und Eingaben in Validierungsfehlern spiegelt; dass OpenTelemetry-Spans Ausnahmen standardmässig samt Nachricht aufzeichnen; dass ein lang laufender Regex-Aufruf der Standardbibliothek alle Threads eines Prozesses blockiert; Warteschlangen- und Parallelitätsparameter der Inferenzserver. Die Mermaid-Diagramme wurden mit dem Mermaid-Parser (Version 11) syntaktisch geprüft, die Darstellung auf GitHub jedoch nicht.

## 13. Offene Punkte und Entscheidungen für den Auftraggeber

Festgestellte Lücken und Widersprüche der Spec (Details in der strukturierten Track-Zusammenfassung): GAP-ARCH-01 Zeitpunkt des Audit-Starts; GAP-ARCH-02 unvollständiger Fehlervertrag; GAP-ARCH-03 Umfang des Egress-Rechecks; GAP-ARCH-04 Mehrturn-Chat und Platzhalter; GAP-ARCH-05 Payload-Limit gegenüber Classifier-Kontext; GAP-ARCH-06 Plane-Zuordnung von Preview, Simulation, Verbindungstest; GAP-ARCH-07 Webchat-Authentisierung und Session-Speicher; GAP-ARCH-08 Hintergrundjobs ohne Komponente; GAP-ARCH-09 Ausfall des Zähler-Stores; GAP-ARCH-10 Reproduzierbarkeit ohne Engine-/Classifier-Version im Audit; GAP-ARCH-11 Egress-Policy «nur für Router»; GAP-ARCH-12 Ingress/WAF als Rohtext-Vertrauensbereich; GAP-ARCH-13 dedizierte Data Plane je Kunde; GAP-ARCH-14 Wirkung von Widerruf und Deaktivierung auf laufende Requests; GAP-ARCH-15 Zuschnitt des Detector-Ports; GAP-ARCH-16 Abbruch- und Shutdown-Semantik; GAP-ARCH-17 Herkunft und Versionierung der Systemvorlage.

| Nr. | Entscheidung | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Prozessrollen bereits im Pilot trennen? | (a) Profil `split` für SaaS-Pilot, `all-in-one` nur lokal und kleine On-Prem-Installation; (b) überall ein Prozess | (a): geringer Mehraufwand, deutlich kleinerer Schadensradius |
| 2 | Audit-Modell | (a) drei Ereignisse pro freigegebenem Request; (b) zwei Ereignisse | (a): nur so ist nach einem Abbruch belegbar, ob Daten das Gateway verlassen haben |
| 3 | Zähler-Dienst | (a) PostgreSQL zuerst, Valkey bei Messbedarf; (b) Valkey von Beginn an | (a): weniger Betriebsteile, On-Prem ohne Zusatzdienst |
| 4 | Frontend | (a) Vite-SPA + BFF im Gateway; (b) Next.js | (a) |
| 5 | Mehrturn-Chat im MVP | (a) deterministische Platzhalter-Nummerierung über den ganzen Request, Platzhalter in Assistant-Nachrichten des Verlaufs bleiben stehen, Einschränkung dokumentiert; (b) Browser hält den transformierten Verlauf, Gateway vergibt neue Nummern oberhalb der vorhandenen (braucht Erweiterung der Antwort); (c) Webchat im MVP nur einzelne Anfragen ohne Verlauf | (a) als Arbeitsannahme, Entscheid gemeinsam mit Privacy- und UX-Track vor UI-01 |
| 6 | Fehlersemantik bei «nicht sicher analysierbar» und Angabe des Providerkontakts | (a) inhaltsbedingt → 403 POLICY_BLOCKED, infrastrukturbedingt → 503; Fehler enthält `egress_state`; (b) alles 503 | (a): verhindert nutzlose Wiederholungen und macht Kostenfolgen sichtbar |
| 7 | Grössenlimit im MVP | (a) Limit an gemessene Classifier-Kapazität koppeln; (b) 64 KiB beibehalten und Überlänge sperren; (c) Segmentierung bauen | (a) für den Pilot, (c) als Vorbereitung auf Dateien |
| 8 | Basisversionen | (a) Python 3.14, PostgreSQL 18; (b) Python 3.12, PostgreSQL 16/17 | (a), nach Kompatibilitätsprüfung aller Abhängigkeiten |
| 9 | Standardumfang des Egress-Rechecks | (a) deterministisch, LLM-Wiederholung per Policy; (b) immer zweite LLM-Klassifizierung | (a), Bestätigung durch Benchmark des Local-AI-Tracks |

## 14. Auswirkungen auf das Backlog

Bestehende Spec-Tickets bleiben erhalten; `ARCH-01` ist das Spec-Ticket «ADRs und Datenfluss/Threat Model». Neue Tickets dieses Tracks:

| Ticket | Inhalt | Hängt ab von | Wirkt auf | Grösse | Abnahme |
|---|---|---|---|---|---|
| ARCH-02 | ADR-Entwürfe 001 und 009 bis 022 (Architekturanteil) | ARCH-01 | alle | M | Review durch Chefarchitekt und Security |
| ARCH-03 | Repo-Skeleton als uv-Workspace mit Paketgrenzen, Importverträgen IR-01 bis IR-09 und Fitnesstests als CI-Gate | ARCH-02 | SEC-01 | M | Verstoss gegen jede Regel lässt die CI fehlschlagen (Negativbeispiele) |
| ARCH-04 | `SensitiveText`/`SecretValue`, ereignisbasiertes Logging, Telemetrie-Allowlist, Canary-Harness | ARCH-03 | AUD-01, PRIV-01, T08, T19 | M | Canary-Lauf über Normal-, Fehler- und Absturzpfade ohne Fund |
| ARCH-05 | Walking Skeleton des Lifecycles L1 bis L12 mit Fake Provider und skriptbarem Classifier, typisierte Belege | ARCH-03, ARCH-04 | API-01, PRIV-02, ROUTE-01 | L | Fehlerpfad-Matrix F01 bis F27 als parametrisierter Test grün |
| ARCH-06 | Deadline-Budget, Admission, Classifier-Warteschlange mit Prioritäten, Lastabwurf | ARCH-05 | COST-01, T11 | M | Lasttest: Limits atomar, kein Request ohne Abschlussereignis |
| ARCH-07 | `PolicySnapshot`, Laden in einer Transaktion, Egress-Gate | ARCH-05, DB-01 | POL-01, T09 | M | Paralleltest Aktivierung/Rollback: eine Policy-Version pro Request in Header und Audit |
| ARCH-08 | Audit-Ereignismodell mit drei Ereignissen, abgeschirmter Abschluss, Reconciler-Job | DB-01 | AUD-01, T14 | M | Absturz- und Abschlussfehler-Tests erzeugen `request.incomplete` und Alarm |
| ARCH-09 | Prozessrollen `data`/`control`/`jobs`, Compose-Profile `all-in-one` und `split`, Readiness-Semantik | ARCH-03 | OPS-01 | M | Rolle `control` hat nachweislich weder Egress noch Classifier-Zugriff |
| ARCH-10 | `CounterPort` mit PostgreSQL-Adapter, Messpunkte für die Valkey-Entscheidung | ARCH-06, DB-01 | COST-01 | M | T11 mit mehreren Instanzen grün; Messbericht |
| ARCH-11 | BFF-Modul: Session in PostgreSQL, Cookie nur auf `/bff/*`, CSRF | IAM-01 | UI-01, T06 | M | Rollen- und Token-Matrix, CSRF-Negativtests |
| ARCH-12 | Stufenmetriken und Auswertung der Aufteilungskriterien | ARCH-05 | OPS-01 | S | Dashboard mit Messgrössen aus 10.1 |
| SPIKE-ARCH-01 | Validierungscode unter `spikes/`: striktes JSON-Parsing mit Ablehnung doppelter Schlüssel, Ersatz der Framework-Fehlerantwort, Body-Limit, import-linter gegen Standardbibliothek, Dauer des Regel-Scans bei 64 KiB | – | ARCH-03, ARCH-05 | S | Kurzbericht mit Messwerten; unverifizierte Punkte aus Abschnitt 12 geklärt |

Auswirkungen auf Spec-Tickets: **AUD-01** wird Voraussetzung für den ersten vertikalen Slice (nicht erst vor dem ersten echten Provideraufruf, §11), weil der Lifecycle ohne Audit-Belege nicht kompiliert. **API-01** erhält die offenen Fehlercodes aus GAP-ARCH-02. **PRIV-01** liefert den Port in der Form «Rohresultat». **COST-01** baut auf `CounterPort`. **UI-01** ist bis zum Entscheid über ADR-019 (Mehrturn) blockiert. **DB-01** ergänzt Session-Tabelle, Ereignistypen und Profilversionen im Audit (Schnittstelle zu Track data).
