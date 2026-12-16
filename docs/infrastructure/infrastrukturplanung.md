# Infrastrukturplanung Gateway AI

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — DevOps/Platform Engineer · Bezug: Master-Spezifikation v0.2

## 1. Zweck, Geltungsbereich und Lesehilfe

Dieses Dokument konkretisiert Master v0.2 §08 (Infrastructure, Deployment & Operations) sowie die betriebsrelevanten Teile aus §02 (Request Lifecycle, Trust Boundaries), §04 (Security) und §10 (Tests T03, T07, T08, T12, T15, T19). Ziel ist ein Betriebskonzept, das ein sehr kleines Team sicher betreiben kann, mit klar getrennten Netzwerkzonen und überprüfbar ohne Rohtext-Persistenz.

**Abgrenzung:** Preise und Kosten behandelt ein internes Dokument (nicht im Repo). Die Kapazitätsrechnung liegt im Track «scale», die Wahl der Inferenz-Runtime und des Modells im Track «local-ai». Rechtliche Aussagen sind technischer Entwurf, keine Rechtsberatung.

**Kennzeichnungen:**

- «Master v0.2 §NN …» = Spec-Bezug. `[Qn]` = externe Quelle gemäss Abschnitt 18, Abrufdatum 14.12.2026.
- **ANNAHME** = begründeter Vorschlag ohne Spec-Vorgabe. **UNVERIFIZIERT (Modellwissen)** = nicht gegen eine Quelle geprüft.
- IDs dieses Dokuments: Betriebsanforderungen `OPS-INF-nn`, Lücken `GAP-INF-nn`, Risiken `RISK-INF-nn`, Runbooks `RB-nn`, Tickets `INFRA-nn`. Das Präfix `INF` verhindert Kollisionen mit anderen Tracks und mit dem Spec-Ticket `OPS-01`.
- Alle Konfigurationsbeispiele sind illustrativ, nicht ausgeführt und im Spike INFRA-01 zu validieren. Hostnamen nutzen `example.test`, Digests sind Platzhalter.

## 2. Betriebsanforderungen (abgeleitet)

| ID | Anforderung | Herkunft |
|---|---|---|
| OPS-INF-01 | Sieben Netzwerkzonen (Ingress, App, Detector/Inferenz, DB, Zähler, Egress, Management) mit Default-Deny zwischen den Zonen; nur die Flüsse aus Abschnitt 3.4 sind erlaubt. | §08 Baseline, §02 Trust Boundaries |
| OPS-INF-02 | Nur der Provider Router erreicht freigegebene Provider-Hosts; der Inferenzdienst hat keinen Egress (auch kein DNS nach aussen). | §08 Baseline, §08 Local AI Deployment, §04 SSRF |
| OPS-INF-03 | Kein Rohtext auf persistentem Speicher: kein Swap, keine Core-Dumps, kein Body-Logging, keine Platten-Pufferung im Reverse Proxy. | Leitplanken, §02 Lifecycle 1 und 8 |
| OPS-INF-04 | Container-Baseline: non-root, read-only Root-FS, alle Capabilities entfernt, CPU/RAM-Limits, gepinnte Image-Digests, kein Docker-Socket. | §08 Baseline |
| OPS-INF-05 | Secrets werden zur Laufzeit als Dateien injiziert, nie in Images, Repo, Logs oder CI-Ausgaben. | §08 Baseline, §04 Secret Exposure |
| OPS-INF-06 | Backup mit RPO ≤ 24 h und RTO ≤ 4 h für persistente Metadaten; Restore wendet Löschaufträge und Widerrufe erneut an. | §08 Ziele, §05 Retention |
| OPS-INF-07 | Observability nur über eine Metadaten-Allowlist; verbotene Labels gemäss Abschnitt 11.2. | §08 Beobachtbarkeit, §04 Audit |
| OPS-INF-08 | Reproduzierbares Deployment aus IaC und signierten Artefakten; kein produktiver Deploy ohne manuelle Freigabe. | §08 Baseline, §08 CI/CD, §12 DoD |
| OPS-INF-09 | Ausserhalb der Produktion ausschliesslich synthetische Daten; keine Produktionskopien. | §08 Environments, §10 Testdaten |
| OPS-INF-10 | Variante B funktioniert ohne Internet, ohne Lizenz-Heartbeat und ohne Telemetrie. | §08 Varianten, T15 |
| OPS-INF-11 | Rohtext, der eine Host-Grenze überquert (Gateway → Inferenz), wird verschlüsselt übertragen. | §04 Auth und Schlüssel (ANNAHME zur Konkretisierung, siehe GAP-INF-05) |
| OPS-INF-12 | Alle Hosts laufen in UTC mit überwachter Zeitsynchronisation. | ANNAHME (GAP-INF-16) |

## 3. Zielbilder der Deployment-Varianten

### 3.1 Netzwerkzonen

| Zone | Inhalt | Erreichbarkeit | Egress |
|---|---|---|---|
| Z1 Ingress | Reverse Proxy: TLS, Rate-Limit, Body-Limit 64 KiB | einzige öffentlich erreichbare Zone (443/tcp) | nur zu Z2 |
| Z2 App | Gateway (Data Plane, Control Plane, BFF) und Provider Router | nur aus Z1 | Gateway: Z3 (nur Klassifikation), Z4, Z5, Router, IdP via Z6. Router: Z6 (Provider, in Variante A auch KMS-Endpunkt); bei lokaler Route zusätzlich der Generationsserver in Z3 |
| Z3 Detector/Inferenz | Klassifikations-Inferenz; optional getrennter lokaler Generationsserver. Beide hängen an getrennten internen Netzen: Klassifikation nur mit dem Gateway, Generationsserver nur mit dem Router (§08 «Trennung von Privacy-Klassifikation und generativem LLM») | nur aus Z2 | keiner |
| Z4 DB | PostgreSQL mit RLS | nur aus Z2, Migrations- und Backup-Job | keiner (Backups zieht Z7) |
| Z5 Zähler | Valkey (quelloffen, BSD-Lizenz `[Q27]`) nur für Zähler, ohne Persistenz | nur aus Z2 | keiner |
| Z6 Egress | Egress-Proxy mit FQDN-Allowlist | nur aus Z2 | nur freigegebene Host:Port-Paare |
| Z7 Management | Metriken, Logs, Alarmierung, Backup-Ziel, KMS/Secret Store, Admin-Zugang | nur über VPN/Bastion mit MFA | Plattform-Egress gemäss Abschnitt 3.5 |

Der Router ist im Zielbild ein eigener Prozess (gleiches Image, eigener Einstiegspunkt). Damit hat der Prozess, der Rohtexte hält, keine Route zu Providern, und der Prozess mit Provider-Schlüsseln sieht nur die bereits transformierte Allowlist-Payload. Das ist eine Konkretisierung von §08 «separate Egress-Policy nur für Router» und als ADR zu entscheiden (Abschnitt 19, E-03; GAP-INF-02).

### 3.2 Variante A — Managed SaaS (Schweizer Rechenzentrum als Ziel)

```mermaid
flowchart LR
  subgraph EXT["Extern (nicht vertrauenswürdig)"]
    CL["Clients: Webchat und API"]
    IDP["OIDC Identity Provider"]
    LLM["Freigegebene LLM-Provider"]
  end
  subgraph CH["Freigegebene Region Schweiz"]
    subgraph Z1["Z1 Ingress"]
      RP["Reverse Proxy<br/>TLS, Rate-Limit, Body-Limit"]
    end
    subgraph Z2["Z2 App (privat)"]
      GW["Gateway<br/>Data Plane, Control Plane, BFF"]
      RT["Provider Router"]
    end
    subgraph Z3["Z3 Inferenz (privat, kein Egress)"]
      CLS["Klassifikations-Inferenz<br/>GPU-Host"]
    end
    subgraph Z4["Z4 DB (privat)"]
      PG[("PostgreSQL mit RLS")]
    end
    subgraph Z5["Z5 Zähler (privat)"]
      VK[("Valkey ohne Persistenz")]
    end
    subgraph Z6["Z6 Egress"]
      EP["Egress-Proxy<br/>FQDN-Allowlist"]
    end
    subgraph Z7["Z7 Management"]
      OBS["Metriken, Logs, Alarme"]
      BK["Backup-Speicher<br/>zweiter Standort"]
      KMS["KMS / Secret Store"]
    end
  end
  CL -->|"443/tcp TLS 1.2+"| RP
  RP -->|"8080/tcp"| GW
  GW -->|"Inferenz-Port, verschlüsselt"| CLS
  GW -->|"5432/tcp TLS"| PG
  GW -->|"6379/tcp TLS"| VK
  GW -->|"8081/tcp, nur transformierte Payload"| RT
  RT -->|"3128/tcp CONNECT"| EP
  GW -->|"3128/tcp, nur IdP-Hosts"| EP
  EP -->|"443/tcp"| LLM
  EP -->|"443/tcp"| IDP
  RT -.->|"Schlüssel entpacken, über Egress-Proxy"| KMS
  OBS -.->|"Scrape, nur Metadaten"| GW
  PG -.->|"verschlüsselte Backups"| BK
```

Besonderheiten Variante A: Datenbank, Backups, Secrets und Monitoring liegen in der freigegebenen Region (Master v0.2 §08 Varianten). Ein Schweizer Gateway bedeutet nicht automatisch Schweizer Modellverarbeitung; die Region des LLM-Providers ist je Route zu dokumentieren (§08, §09). Das Diagramm zeigt die Datenbank als eigene Zone im privaten Netz. Wird sie als verwalteter Dienst des Hosters bezogen (Abschnitt 19, E-04), verlässt der Fluss F04 den eigenen Host und braucht einen eigenen, fest konfigurierten Ausgang (Egress-Klasse E4, Abschnitt 3.5); die Bedingungen dafür stehen in Abschnitt 7.

### 3.3 Variante B — Single-Tenant On-Prem (offline-tauglich)

```mermaid
flowchart LR
  subgraph KN["Kundennetz"]
    CL["Clients im Kundennetz"]
    IDP["Kundeneigener IdP"]
    NTP["Kunden-NTP"]
    BKT["Kunden-Backup-Ziel"]
    subgraph HOST["Gateway-Host(s) des Kunden"]
      subgraph Z1["Z1 Ingress"]
        RP["Reverse Proxy<br/>Zertifikat aus Kunden-PKI"]
      end
      subgraph Z2["Z2 App"]
        GW["Gateway"]
        RT["Provider Router"]
      end
      subgraph Z3["Z3 Inferenz (kein Egress)"]
        CLS["Klassifikations-Inferenz"]
        GEN["Lokaler Generationsserver<br/>(OpenAI-kompatibel)"]
      end
      subgraph Z4["Z4 DB"]
        PG[("PostgreSQL mit RLS")]
      end
      subgraph Z5["Z5 Zähler"]
        VK[("Valkey ohne Persistenz")]
      end
      subgraph Z6["Z6 Egress (optionales Profil)"]
        EP["Egress-Proxy"]
      end
    end
  end
  EXT["Externer LLM-Provider<br/>nur bei bewusster Freigabe"]
  CL -->|"443/tcp TLS"| RP
  RP -->|"8080/tcp"| GW
  GW -->|"Inferenz-Port, nur intern"| CLS
  GW -->|"5432/tcp"| PG
  GW -->|"6379/tcp"| VK
  GW -->|"8081/tcp"| RT
  RT -->|"lokale Route, nur intern"| GEN
  GW -->|"443/tcp OIDC"| IDP
  HOST -.->|"123/udp"| NTP
  PG -.->|"verschlüsselte Dumps"| BKT
  RT -.->|"3128/tcp, nur mit Profil external-route"| EP
  EP -.->|"443/tcp, Allowlist des Kunden"| EXT
```

Besonderheiten Variante B: Standardauslieferung ohne Provider-Egress; der Egress-Proxy für Provider-Hosts wird nur mit dem Profil `external-route` gestartet. Der Zugriff auf den Kunden-IdP (F09) erhält einen eigenen, auf den IdP-Host beschränkten Ausgang (Proxy-Eintrag oder Host-Firewall-Regel); alle übrigen Container bleiben an internen Netzen. Kein Lizenz-Heartbeat, keine Telemetrie, keine automatische Update-Prüfung (§08 Varianten). Updates kommen als signiertes Offline-Bundle (Abschnitt 15). T15 prüft den Betrieb mit deaktiviertem Internet.

### 3.4 Flussmatrix (verbindlich; alles andere ist verboten)

Ports sind Vorschläge und in IaC als Variablen geführt.

| Nr. | Quelle → Ziel | Port/Protokoll | Zweck | A | B |
|---|---|---|---|---|---|
| F01 | Client → Z1 | 443/tcp, TLS 1.2+ (bevorzugt 1.3) | Data Plane, Control Plane, Webchat | ja | ja (Kundennetz) |
| F02 | Z1 → Gateway | 8080/tcp | Weiterleitung nach TLS-Terminierung | ja | ja |
| F03 | Gateway → Inferenz | Runtime-Port (Track local-ai) | Klassifikation, Rohtext nur im RAM | ja, über Host-Grenze verschlüsselt | ja |
| F04 | Gateway → PostgreSQL | 5432/tcp, TLS | Metadaten, Policies, Audit | ja | ja |
| F05 | Gateway → Valkey | 6379/tcp, TLS/Auth | Zähler, keine Promptdaten | ja | ja |
| F06 | Gateway → Router | 8081/tcp | transformierte Allowlist-Payload | ja | ja |
| F07 | Router → Egress-Proxy → Provider | 3128/tcp, dann 443/tcp | freigegebene externe Route | ja | optional |
| F08 | Router → lokaler Generationsserver | Runtime-Port | lokale Route (§01 P05) | optional | ja |
| F09 | Gateway → IdP | 443/tcp (A via Egress-Proxy) | OIDC Discovery, JWKS, Token-Tausch | ja | ja (Kunden-IdP) |
| F10 | Router → KMS/Secret Store | 443/tcp über den Egress-Proxy mit eigenem Allowlist-Eintrag (A) oder lokal (B) | Provider-Schlüssel entpacken | ja | lokal |
| F11 | Z7 → alle Zonen | Metrik-Ports, 22/tcp | Scrape, Abholen der Logs und Administration über VPN/Bastion | ja | Kundenbetrieb |
| F12 | Backup-Job → Z4 → Backup-Ziel | 5432/tcp, 443/tcp | verschlüsselte Backups | ja | Kundenziel |
| F13 | Hosts → NTP, Paketquellen, Registry | 123/udp, 443/tcp | Plattform-Egress auf Host-Ebene | ja | nur NTP |
| F14 | Router → PostgreSQL | 5432/tcp, TLS, eigene nur lesende DB-Rolle | Schlüssel-Chiffrat und Routenkonfiguration lesen; nur falls der ADR zur Egress-Architektur diese Option wählt (Abschnitt 9.2) | offen (ADR) | offen (ADR) |

Ausdrücklich verboten und zu testen: Inferenz → irgendwohin ausser Antwort an das Gateway; Generationsserver → irgendwohin ausser Antwort an den Router; Gateway → Generationsserver direkt; Router → Klassifikations-Inferenz; DB/Valkey → Internet; Gateway → Provider direkt; Ingress → DB/Inferenz; Client → Z2–Z7; Container → Dienste des Hosts (SSH, Exporter, Resolver); jeder nicht gelistete Fluss.

### 3.5 Egress-Klassen

§08 nennt nur die Egress-Policy des Routers. Im Betrieb gibt es weitere notwendige Ausgänge, die sauber zu trennen sind (GAP-INF-01):

| Klasse | Wer | Wohin | Kontrolle |
|---|---|---|---|
| E1 Provider | nur Router | freigegebene Provider-Host:443 | Egress-Proxy-Allowlist, Firewall, Alarm bei Ablehnung |
| E2 Identität | nur Gateway (Auth-Modul) | IdP-Hosts | eigener Allowlist-Eintrag, getrennt von E1 |
| E3 Plattform | Host/Management, nie App-Container | NTP, Paketquellen, Registry, Backup-Ziel, Alarmversand, ACME | Host-Firewall mit Zielliste; in Variante B weitgehend entfallend |
| E4 Hoster-Dienste im Anfragepfad (nur Variante A) | Router (KMS); Gateway und gegebenenfalls Router (verwalteter Datenbank- oder Zählerdienst, falls gewählt) | fest konfigurierte Endpunkte des Hosters in der freigegebenen Region | je Dienst eigener Allowlist-Eintrag bzw. eigene Firewall-Regel auf Ziel und Port; TLS mit Zertifikatsprüfung; getrennt von E1 und E2; entfällt, wenn Datenbank und Schlüsselverwaltung selbst betrieben werden |

## 4. Umgebungen

| Merkmal | Local | CI | Staging | Production |
|---|---|---|---|---|
| Plattform | Docker Compose auf Entwicklergerät | ephemere GitHub-gehostete Runner | eigene VM(s), eigenes Konto/Projekt beim Hoster | eigene VM(s), eigenes Konto/Projekt, getrennte Netze |
| Provider | Fake Provider | Fake Provider | Fake Provider; echter Provider erst nach Freigabe (§11 «Sprints nutzen Fake Provider bis alle Egress-Gates aktiv sind») | freigegebene Routen |
| Inferenz | lokal (Entwicklungs-GPU oder CPU) | Stub-Classifier; GPU-Tests ausserhalb der PR-Pipeline (GAP-INF-11) | Zielruntime auf GPU | Zielruntime auf GPU |
| IdP | Test-OIDC-Container | Test-OIDC-Container | eigener IdP-Mandant | produktiver IdP |
| Daten | synthetische Fixtures | synthetische Fixtures | synthetisch; keine Produktionskopien | Kundenmetadaten, keine Rohtexte |
| Secrets | offensichtlich unechte Werte aus `.env.example` | keine echten Secrets in PR-Jobs; Signatur nur auf `main`/Tags | eigener Satz, eigener KMS-Schlüssel | eigener Satz, eigener KMS-Schlüssel |
| Zugang | Entwickler | GitHub-Berechtigungen | Team über VPN mit MFA | eingeschränkte Operatorrolle, Freigabe, Break-Glass protokolliert |
| Internet | nicht nötig (Stack hat keinen externen Pfad) | nur für Abhängigkeiten im Build | Plattform-Egress E3 | E1–E4 gemäss Allowlist |
| Deployment | `docker compose up` | je Job neu | automatisch nach Merge auf `main` | manuelle Freigabe (Abschnitt 8) |

Regeln: Staging und Production teilen weder Konten noch Datenbanken, Secrets, KMS-Schlüssel oder Netze (§08 Environments). Fehleranalyse in der Produktion erfolgt über Metadaten und reproduzierende synthetische Fälle; ein Datenabzug in tiefere Umgebungen ist ausgeschlossen. Der lokale Stack leitet den Fake Provider über denselben Egress-Proxy, damit Egress-Tests (T07) denselben Pfad prüfen wie später die Produktion.

## 5. Container-Baseline und Egress-Kontrolle

### 5.1 Baseline-Kontrollen

| Kontrolle (§08 Baseline) | Umsetzung in Compose | Umsetzung auf der Zielplattform |
|---|---|---|
| non-root | `user: "<uid>:<gid>"`; Images mit festem unprivilegiertem Benutzer; Ingress lauscht auf Port > 1024 | identische Compose-Datei; CI-Check lehnt Root-Benutzer ab |
| read-only Root-FS | `read_only: true`, beschreibbar nur `tmpfs` (klein, `noexec,nosuid`) | identisch; PostgreSQL als Ausnahme mit dediziertem Datenvolume |
| dropped capabilities | `cap_drop: [ALL]`, `security_opt: ["no-new-privileges:true"]`, Standard-Seccomp-Profil | identisch; kein `privileged`, keine Host-Namespaces |
| CPU/RAM-Limits | `cpus`, `mem_limit`, `memswap_limit` = `mem_limit` (kein Swap für den Container, `[Q31]`), `pids_limit` | identisch; Werte aus Track «scale» |
| gepinnte Image-Digests | `image: name@sha256:<digest>`; keine Tags | Deploy-Skript verweigert Images ohne Digest und ohne gültige Signatur |
| kein Docker-Socket | kein Mount von `/var/run/docker.sock`; CI-Check auf Compose-Dateien | identisch; Socket-Zugriff nur für root auf dem Host |
| keine Core-Dumps | `ulimits: { core: 0 }` | zusätzlich Host-Einstellungen (Abschnitt 12) |
| Secrets zur Laufzeit | Compose `secrets:` aus Dateien in einem tmpfs des Hosts; die Dateien müssen für den unprivilegierten Container-Benutzer lesbar sein (Rechtevergabe im Spike INFRA-01 prüfen) | Bereitstellung durch Konfigurationsmanagement bzw. KMS-Abruf beim Start. Weil das tmpfs einen Neustart nicht überlebt, stellt eine Boot-Einheit die Secrets ohne manuellen Eingriff wieder her (KMS-Abruf mit Maschinenidentität oder an den Host gebundene Entschlüsselung); sonst verlangt jeder ungeplante Neustart einen Operator-Eingriff und belastet Verfügbarkeit und RTO |
| Modelle unveränderlich | Modell-Volume `:ro`; kein Schreibpfad im Inferenzcontainer | identisch; Digest-Prüfung vor Start |

GPU und Inferenz (§08 Local AI Deployment): `cpus` und `mem_limit` begrenzen CPU und Arbeitsspeicher des Inferenzcontainers, nicht aber den GPU-Speicher (**UNVERIFIZIERT (Modellwissen)**; im Spike INFRA-01 prüfen). Klassifikation und lokaler Generationsserver erhalten deshalb je eine eigene GPU oder ein in der Runtime fest konfiguriertes Speicherbudget. Parallelität, begrenzte Warteschlange und Timeouts werden im Gateway und in der Runtime gesetzt (Werte aus den Tracks «local-ai» und «scale»); eine volle Warteschlange führt zur Ablehnung, nie zu einer Ausweichroute.

### 5.2 Compose-Referenz (Auszug, illustrativ)

```yaml
# infra/compose/compose.yaml (excerpt). Digests are placeholders.
x-hardened: &hardened
  read_only: true
  user: "10001:10001"
  cap_drop: [ALL]
  security_opt: ["no-new-privileges:true"]
  tmpfs: ["/tmp:rw,noexec,nosuid,size=16m"]
  ulimits: { core: 0 }
  pids_limit: 256
  restart: unless-stopped

services:
  ingress:
    <<: *hardened
    image: registry.example.test/gateway-ai/ingress@sha256:<digest>
    ports: ["443:8443"]
    networks: [public, edge]
  gateway:
    <<: *hardened
    image: registry.example.test/gateway-ai/gateway@sha256:<digest>
    networks: [edge, detect, data, route, egress_idp]
    secrets: [db_app_password, api_key_pepper, session_key]
    mem_limit: 1g
    memswap_limit: 1g          # equal to mem_limit: no swap for this container
    cpus: 2.0
  router:
    <<: *hardened
    image: registry.example.test/gateway-ai/gateway@sha256:<digest>
    command: ["router"]        # same image, separate process without raw text
    networks: [route, egress_rt]
    secrets: [provider_kek_ref]
  classifier:
    <<: *hardened
    image: registry.example.test/gateway-ai/classifier@sha256:<digest>
    networks: [detect]         # internal only: no route to the outside
    volumes: ["models:/models:ro"]
    deploy:
      resources:
        reservations:
          devices: [{ driver: nvidia, count: 1, capabilities: [gpu] }]
  egress-proxy:
    <<: *hardened
    image: registry.example.test/gateway-ai/egress-proxy@sha256:<digest>
    # the only service with an external route; one allowlist per source network
    networks: [egress_rt, egress_idp, egress_ext]

networks:
  public: {}
  edge: { internal: true }
  detect: { internal: true }
  data: { internal: true }
  route: { internal: true }
  egress_rt: { internal: true }    # router -> proxy: provider and KMS hosts only
  egress_idp: { internal: true }   # gateway -> proxy: IdP hosts only
  egress_ext: {}

secrets:
  db_app_password: { file: /run/gateway-secrets/db_app_password }
  api_key_pepper: { file: /run/gateway-secrets/api_key_pepper }
  session_key: { file: /run/gateway-secrets/session_key }
  provider_kek_ref: { file: /run/gateway-secrets/provider_kek_ref }
```

Compose erzeugt mit `internal: true` ein extern isoliertes Netz `[Q29]`. PostgreSQL und Valkey (im Auszug weggelassen) hängen nur am Netz `data`. Ein lokaler Generationsserver (im Auszug weggelassen) erhält ein eigenes internes Netz, das er nur mit dem Router teilt, nie das Netz `detect`. Gateway und Router erreichen den Egress-Proxy über zwei getrennte Netze (`egress_idp`, `egress_rt`): In einem gemeinsamen Netz hinge die Trennung der Allowlists E1/E2 allein an Container-IP-Adressen, und der Prozess mit Rohtexten hätte einen Netzpfad zum Provider-Listener des Proxys. Im lokalen Stack ersetzt ein internes Netz `provider_sim` mit dem Fake Provider das Netz `egress_ext`; damit hat lokal kein Container einen Internetpfad.

### 5.3 Egress-Kontrolle in Schichten

1. **Topologie:** Nur der Egress-Proxy hängt an einem Netz mit Aussenroute. Gateway, Router, Inferenz, DB und Zähler hängen ausschliesslich an internen Netzen.
2. **Egress-Proxy:** erlaubt nur `CONNECT` auf explizit gelistete FQDN:443, getrennte Listen je Quellnetz: E1 und der KMS-Endpunkt aus E4 für `egress_rt` (Router), E2 für `egress_idp` (Gateway). Die Zuordnung erfolgt über den Listener bzw. das Quellnetz, nicht über einzelne Container-Adressen. Keine Weiterleitungen, keine Wildcards, keine Client-URLs (§02 Lifecycle 6, §04 SSRF). Jede Ablehnung erzeugt einen Zähler und einen Alarm. Der Proxy terminiert kein TLS und sieht keinen Inhalt. Er ist damit Teil der fail-closed-Kette: fällt er aus, stehen externe Route und Anmeldung.
3. **Host-Firewall:** Default-Deny für ausgehenden Verkehr der Container-Bridges; Regeln in der Kette `DOCKER-USER`, die Docker für eigene Filterregeln vorsieht `[Q30]`. Ausgehend erlaubt ist nur das Subnetz von `egress_ext` zu 443/tcp. Das Ingress-Netz `public` darf keine neuen ausgehenden Verbindungen aufbauen. Zwei Punkte sind zusätzlich zu regeln: Erstens gilt `DOCKER-USER` für weitergeleiteten Verkehr; Verbindungen aus Containern zu Diensten des Hosts selbst (SSH, Metrik-Exporter) laufen über die Eingangsregeln des Hosts und werden dort für alle Container-Bridges gesperrt (ANNAHME zur Kettenzuordnung, Nachweis im Spike INFRA-01). Zweitens existiert `DOCKER-USER` nur mit dem iptables-Backend; im nftables-Backend, das Docker seit Version 29.0.0 als experimentell führt, gibt es diese Kette nicht, eigene Regeln liegen dort in separaten Tabellen `[Q30]`. Das Firewall-Backend wird deshalb im Konfigurationsmanagement festgeschrieben und nach jedem Upgrade der Runtime geprüft.
4. **Plattform-Firewall (Variante A):** Security Groups bzw. gleichwertige Regeln des Hosters beschränken zusätzlich den ausgehenden Verkehr je VM (z. B. Inferenz-VM ohne öffentliche IP und ohne ausgehende Regel). Wo der Hoster keine solche Funktion bietet, trägt die Host-Firewall allein (Abschnitt 7).
5. **DNS:** Ausser dem Egress-Proxy benötigt kein Container externe Namensauflösung; das gilt auch für Gateway und Router, weil der Proxy die Zielnamen auflöst. Der Ingress hängt am nicht internen Netz `public` und wird deshalb von der Firewall-Regel am Ende dieses Punkts erfasst. Laut Release Notes leitet Docker Engine ab Version 26.0.0 DNS-Anfragen von Containern, die nur an internen Netzen hängen, nicht mehr an externe Resolver weiter (Behebung von CVE-2024-29018, Datenabfluss aus internen Netzen über DNS) `[Q39]`. Vorausgesetzt wird deshalb eine Engine-Version mit dieser Korrektur. Der Spike INFRA-01 weist das Verhalten mit einem DNS-Canary für jeden Container nach; zusätzlich sperrt die Host-Firewall ausgehenden DNS-Verkehr für alle Bridges ausser `egress_ext`.
6. **Anwendung:** ein einziger HTTP-Client-Baustein im Router mit fester Endpunktkonfiguration; ein Architekturtest verbietet HTTP-Clients ausserhalb des Routers und des Auth-Moduls (Abstimmung mit Architektur-Track).

### 5.4 Nachweis

| Nachweis | Testbezug |
|---|---|
| Inferenzcontainer: Verbindungsversuch nach aussen (TCP und DNS) scheitert; Zähler der Firewall zeigt den Versuch | T19 |
| Gateway: direkter Verbindungsversuch zu einem Provider-Host scheitert; nur der Router erreicht den Fake Provider | T07 |
| Nicht gelisteter Host über den Egress-Proxy wird abgelehnt und alarmiert | T07, Alarm «unerwarteter Egress» (§08) |
| Gateway: `CONNECT` auf einen Provider-Host über den Proxy wird abgelehnt (falsches Quellnetz); Router: `CONNECT` auf einen IdP-Host wird abgelehnt | T07 |
| Kein Container erreicht einen Dienst des Hosts (SSH, Exporter); Router erreicht die Klassifikations-Inferenz nicht, Gateway den Generationsserver nicht | T07, T19 |
| Canary-Suche in Container-Logs, Journal, Proxy-Logs, Valkey, DB-Dump, Backup, `/tmp`, Metriken | T08, T19 |
| Start ohne Netzwerk: lokale Route funktioniert, kein Verbindungsversuch nach aussen | T15 |
| Statischer Check der Compose-/IaC-Dateien: Root-Benutzer, fehlender Digest, Socket-Mount, `privileged`, fehlende Limits | CI-Gate (Abschnitt 8) |

## 6. Plattformentscheid MVP

### 6.1 Optionen und Bewertung

| Kriterium | P1: VM(s) + Docker Engine/Compose + systemd | P2: VM(s) + Podman/Quadlet + systemd | P3: Managed Kubernetes | P4: Einzelknoten-Kubernetes (leichtgewichtig) | P5: PaaS |
|---|---|---|---|---|---|
| Betriebsaufwand kleines Team | tief | tief bis mittel | hoch (Upgrades, CNI, Policies, Ingress, GPU-Operator) | mittel bis hoch | tief |
| Parität Local ↔ Staging ↔ Prod ↔ On-Prem | hoch (eine Compose-Topologie) | mittel (Quadlet-Units weichen von lokaler Compose-Datei ab) | tief (lokal Compose, sonst Manifeste) | mittel | tief |
| Egress-Kontrolle | Netztopologie + Host-/Plattform-Firewall | wie P1 | NetworkPolicies, abhängig vom CNI | wie P3 | meist nicht steuerbar |
| GPU-Betrieb | NVIDIA-Toolkit auf dem Host | wie P1, weniger verbreitete Dokumentation (**UNVERIFIZIERT**) | zusätzliche Komponenten nötig | wie P3 | in der Regel nicht verfügbar |
| Offline/On-Prem (Variante B) | gut (Bundle + Skript) | gut; passt zu RHEL-nahen Kundenumgebungen | Kunde braucht Cluster | Installation aufwendiger | nicht möglich |
| Privilegien der Runtime | Daemon läuft als root; Socket nicht gemountet | daemonlos, rootless möglich; Härtungsoptionen direkt in Units (`ReadOnly=`, `DropCapability=`, `NoNewPrivileges=`) `[Q32]` | Cluster-Rollenmodell | wie P3 | beim Anbieter |
| Skalierung/Selbstheilung | manuell, Neustart per systemd | wie P1 | automatisch | eingeschränkt | automatisch |
| Kontrolle über Logs/Body-Pufferung | vollständig | vollständig | vollständig, mehr Komponenten zu prüfen | wie P3 | eingeschränkt |

### 6.2 Empfehlung

**P1 für den MVP:** einzelne VM(s) mit Docker Engine, Compose-Plugin und systemd-Unit. Begründung: §08 schreibt lokal Docker Compose vor und nennt Kubernetes «erst bei Bedarf, nicht MVP-Voraussetzung». Eine einzige Topologiedefinition für alle Umgebungen und beide Varianten minimiert Drift (RISK-INF-11) und den Testaufwand für T08/T15/T19. P2 wird im Spike INFRA-01 gegen P1 geprüft (GPU, interne Netze, read-only) und bleibt als Option für On-Prem-Kunden mit Podman-Vorgabe. P3 wird erst geprüft, wenn gemessene Last mehrere App-Knoten oder automatische Skalierung verlangt (Track «scale»). P5 scheidet aus (keine Egress- und Log-Kontrolle, kein GPU).

Kompensation für den root-Daemon in P1: kein Socket-Mount, keine privilegierten Container, unprivilegierte Benutzer in allen Images, `no-new-privileges`, Host-Zugang nur über VPN mit MFA.

### 6.3 Topologie

| Topologie | Aufbau | Einsatz |
|---|---|---|
| T-1 Einzelhost | alle Zonen als getrennte Container-Netze auf einem GPU-Host | Variante B Standard; Local; kleinster Pilot |
| T-2 Getrennt (Empfehlung Variante A) | `app`-VM (Z1, Z2, Z5, Z6), `infer`-VM mit GPU (Z3, keine öffentliche IP), Datenbank als verwalteter Dienst oder `data`-VM (Z4), `mgmt`-VM (Z7) | Staging und Production |

In T-2 überquert Rohtext die Host-Grenze zwischen `app` und `infer`. Dieser Fluss (F03) wird verschlüsselt (WireGuard-Tunnel zwischen den beiden Hosts oder TLS vor dem Inferenzdienst; Entscheid im ADR zur Egress-/Netzarchitektur). Fail-closed bedeutet: fällt die einzige Inferenz-VM aus, steht die externe Route (RISK-INF-01). Dasselbe gilt für jedes andere einfach vorhandene Glied der Anfragekette: Ingress, Gateway, Datenbank (Audit-Start), Zählerdienst, Router, Egress-Proxy und in Variante A der KMS-Endpunkt. Das Verfügbarkeitsziel aus §08 ist deshalb gegen die ganze Kette zu rechnen, nicht nur gegen die Inferenz (GAP-INF-07).

### 6.4 IaC und Konfigurationsmanagement

- **Provisionierung:** OpenTofu. Es ist ein Terraform-Fork unter dem Dach der Linux Foundation, entstanden als Reaktion auf den Lizenzwechsel von Terraform zur BUSL `[Q23]`; die Spec verlangt «Terraform/OpenTofu nach Review» (§08 Baseline). OpenTofu kann State- und Plan-Dateien verschlüsseln `[Q23]`. Der State liegt verschlüsselt in einem Objektspeicher der freigegebenen Region, nie im öffentlichen Repo.
- **Host-Konfiguration:** Ansible (`ansible-core` 2.22.1, GPL-3.0-or-later `[Q24]`), agentenlos über SSH. Rollen: Basishärtung (Abschnitt 12), Firewall, Zeit, Container-Runtime, GPU-Treiber, Deploy des Compose-Bundles. Dieselben Rollen dienen als optionale Härtungshilfe für Variante B.
- **Repo-Aufteilung:** Das öffentliche Repo enthält generische Module und Rollen (`infra/compose`, `infra/tofu/modules`, `infra/ansible/roles`, `infra/onprem`). Umgebungsspezifische Inventare, State-Konfiguration und verschlüsselte Secrets gehören in ein privates Betriebs-Repo (Abschnitt 19, E-05).
- **Review:** jede IaC-Änderung über Pull Request mit Plan-Ausgabe als Artefakt; `apply` für Production nur nach Freigabe (Release Gate «IaC-Review», §08).

## 7. Hosting-Optionen in der Schweiz mit GPU-Fähigkeit

Sachlicher technischer Vergleich auf Basis der Anbieterangaben (Abruf 14.12.2026). Keine Preise in diesem Dokument; die Kostenbewertung liegt intern. Zertifizierungen sind Angaben der Anbieter und ersetzen weder Vertrags- noch Auditprüfung. Der Hosting-Entscheid ist ADR-004 (§02 ADRs) und Sache des Auftraggebers.

| Anbieter | Standorte CH (laut Anbieter) | GPU in CH | Dedizierte Server / Colocation | Managed PostgreSQL | Zertifizierungsangaben (laut Anbieter) | Automatisierung |
|---|---|---|---|---|---|---|
| Exoscale | Zonen CH-GVA-2 (Genf) und CH-DK-2 (Zürich), jeweils in Equinix-Rechenzentren `[Q2]` | Zonenangaben der Vergleichstabelle: A30 und B300 in CH-GVA-2, RTX Pro 6000 in CH-DK-2 `[Q1]`; Freischaltung je Konto vor Entscheid per API prüfen | «Dedicated Hypervisors» als Produkt dokumentiert `[Q5]`; Colocation nicht gefunden | ja, «available in all Zones», tägliche Backups, Point-in-Time-Recovery; Aufbewahrung der Backups je Plan 2 bis 31 Tage `[Q3]`. Der Dienst ist laut Anbieter «powered by Aiven» (Partner für die Steuerungsebene) `[Q3]` `[Q5]`; dieser ist als weiterer Beteiligter für die Subprozessor-Liste zu prüfen. Zugriff über TLS-Endpunkte mit IP-Filter `[Q5]`; private Anbindung nicht verifiziert. Zudem Managed Valkey `[Q5]` | ISO/IEC 27001:2022, 27017:2015, 27018:2019, BSI C5, SOC-2, HDS, CSA STAR `[Q4]` | Terraform-Provider `[Q3]`; Security Groups mit Einschränkung ausgehenden Verkehrs `[Q6]`; KMS als Produkt `[Q4]` `[Q7]` |
| Infomaniak | eigene Rechenzentren, ausschliesslich in der Schweiz `[Q13]` | GPU-Instanzen «hosted in Switzerland» (A2, T4, L4, L40S, A100; H100 auf Anfrage) `[Q8]`; Verfügbarkeit kann je Region variieren `[Q9]` | Housing in eigenen Rechenzentren `[Q12]` | für PostgreSQL am Abrufdatum nicht verfügbar: Der Database Service bietet MySQL an, PostgreSQL ist als «Available soon» gelistet; automatische Backups und Point-in-Time-Recovery sind als Merkmale des Dienstes genannt `[Q10]` | ISO 27001:2022, ISO 9001:2015, ISO 14001:2015, ISO 50001:2018 `[Q11]` | OpenStack, Terraform und API `[Q8]` |
| cloudscale.ch | Rümlang ZH (RMA1) und Lupfig AG (LPG1), jeweils in Rechenzentren Dritter (Betreiber laut Anbieter: NTT bzw. Green) `[Q15]` | GPU-Server mit 1–4 NVIDIA RTX PRO 6000 Max-Q (96 GB VRAM je GPU) `[Q14]` | nicht angeboten bzw. nicht gefunden | über Marketplace-Partner (Managed PostgreSQL und Redis durch VSHN) `[Q17]`; zusätzlicher Unterauftragnehmer | ISO/IEC 27001, 27017, 27018; ISAE-3000-Bericht auf Anfrage `[Q16]` | Terraform-Provider und Ansible `[Q14]`; in der API-Dokumentation keine Firewall-/Security-Group-Ressource gefunden (Stichwortsuche) `[Q18]`, daher Host-Firewall |
| Nine | Rechenzentren im Raum Zürich (Zürich und Rümlang); die GPU-Server stehen laut Anbieter im Rechenzentrum NTT Zürich 1 in Rümlang, also bei einem Drittbetreiber `[Q19]` | dedizierte GPU-Server, «Managed» oder «Root» (H100 NVL, L40S, RTX 4500 Ada, RTX Pro 6000 Blackwell); Miete mit Mindestvertragsdauer von 3 Monaten, keine kurzlebigen Instanzen `[Q19]` | dedizierte Server und Colocation `[Q19]` | MySQL und PostgreSQL als Self-Service-Datenbankdienst laut Anbieter `[Q19]`; Versionen, Wiederherstellung und Netzanbindung nicht verifiziert | ISO 9001 und ISO 27001 `[Q19]` | API und CLI laut Anbieter `[Q19]`; Details nicht verifiziert |
| Green | Lupfig, Dielsdorf, Schlieren, Glattbrugg `[Q20]` | keine eigenen GPU-Instanzen gefunden (Colocation für eigene Hardware) | Colocation: Racks, Cages, Suiten `[Q20]` | nein (nicht Teil des Colocation-Angebots) | auf den geprüften Seiten nicht verifiziert | entfällt |
| AWS, Region Zürich | Region Europe (Zurich) | G6-Instanzen mit NVIDIA L4 verfügbar `[Q21]` | **UNVERIFIZIERT** | **UNVERIFIZIERT (Modellwissen)** | nicht geprüft | Terraform-Provider (**UNVERIFIZIERT**) |
| Google Cloud, Region Zürich | `europe-west6` | G2-Maschinentypen (L4) in den Zonen `-b` und `-c` `[Q22]` | **UNVERIFIZIERT** | **UNVERIFIZIERT (Modellwissen)** | nicht geprüft | Terraform-Provider (**UNVERIFIZIERT**) |
| Microsoft Azure, Switzerland North | Region Switzerland North (Zürich) `[Q40]` | GPU-VM-Verfügbarkeit **UNVERIFIZIERT** (keine belastbare Quelle gefunden) | **UNVERIFIZIERT** | **UNVERIFIZIERT (Modellwissen)** | nicht geprüft | **UNVERIFIZIERT** |

Technische Einordnung (ohne Kosten):

- **IaaS mit GPU, verwaltetem PostgreSQL und Automatisierung unter einem Vertrag** bietet am Abrufdatum laut Anbieterangaben nur Exoscale; auch dort steht hinter dem Datenbankdienst ein Partner (Aiven). Infomaniak bietet GPU und IaaS, verwaltetes PostgreSQL ist erst angekündigt. cloudscale.ch bietet GPU und IaaS; der Datenbankdienst kommt von einem Partner (VSHN). Bei den drei geprüften IaaS-Anbietern mit GPU-Instanzen kommt verwaltetes PostgreSQL somit nicht ohne weiteren Beteiligten aus; das ist für die Subprozessor-Liste (RG-03) und für E-04 massgebend. Nine nennt einen eigenen Self-Service-Datenbankdienst, dessen Eigenschaften nicht verifiziert sind.
- **Öffentlich erreichbare Datenbank:** §08 Baseline verlangt «keine öffentlich erreichbare Datenbank». Ein verwalteter Dienst, der nur über einen Internet-Endpunkt mit IP-Filter erreichbar ist, erfüllt das nicht ohne Weiteres (GAP-INF-18). Er kommt nur in Frage, wenn eine private Anbindung nachgewiesen ist oder der Auftraggeber die Abweichung per ADR freigibt; sonst wird PostgreSQL selbst betrieben.
- **Dedizierte GPU-Server** (Nine) reduzieren die Abhängigkeit von Instanzkontingenten, sind aber nicht kurzfristig auf- und abbaubar (Mindestvertragsdauer); ein Neuaufbau aus IaC und das Ersatzhost-Verfahren (RB-08) sind damit anders zu planen als bei IaaS. In der Variante «Managed» administriert der Anbieter das Betriebssystem; er hätte damit Zugriff auf einen Host mit Rohtexten im RAM und wäre als Unterauftragsbearbeiter mit Zugriffsmöglichkeit zu bewerten.
- **Colocation** mit eigener Hardware ist für ein sehr kleines Team im MVP nicht zu empfehlen (Beschaffung, Ersatzteile, Vor-Ort-Einsätze); sie bleibt eine Option nach dem Pilot.
- **Hyperscaler:** AWS und Google Cloud führen laut den zitierten Quellen GPU-Instanzen in ihrer Region Zürich; für Microsoft Azure ist das nicht verifiziert. Die Konzernzugehörigkeit ausserhalb der Schweiz ist rechtlich gesondert zu bewerten (LEG-01, ADR-004); technisch ist hier nichts abschliessend geprüft.
- **Vor dem Entscheid zu verifizieren** (INFRA-02): tatsächliche GPU-Freischaltung und Kontingent im Konto, Zeit bis zur Bereitstellung eines Ersatz-GPU-Hosts, private Netze zwischen VM und Datenbankdienst, Zugriffsbeschränkung und öffentliche Erreichbarkeit des Datenbankdienstes, unterstützte PostgreSQL-Hauptversionen, Aufbewahrungsdauer der Dienst-Backups im Verhältnis zu den 30 Tagen aus §05, Schlüsselhoheit für Backups, Objektspeicher am zweiten Standort, Rechenzentrumsbetreiber, Supportzugriffe und Unterauftragnehmer (auch jene hinter verwalteten Diensten).

PostgreSQL: unterstützt sind laut Projektseite aktuell die Hauptversionen 15 bis 19; 19.0 erschien am 19.11.2026, 18 am 25.09.2025 `[Q25]`. Für den MVP wird eine Version mit mindestens einem Jahr Produktionsreife empfohlen (17 oder 18; ANNAHME, Abstimmung mit dem Datenbank-Track und dem Angebot des Hosters).

## 8. CI/CD-Pipeline (GitHub Actions)

### 8.1 Stufenmodell

```mermaid
flowchart LR
  PR["Pull Request"] --> A["S1 Lint und Typecheck"]
  A --> B["S2 Unit-Tests"]
  B --> C["S3 Integration<br/>Postgres RLS, Fake Provider"]
  C --> D["S4 Scans<br/>SCA, Secrets, SAST, Lizenzen, SBOM, IaC"]
  D --> E["S5 Image-Build und Stack-Test<br/>Canary und Egress"]
  E --> M["Merge auf main"]
  M --> F["S6 Build, SBOM, Signatur, Provenance"]
  F --> G["S7 Deploy Staging"]
  G --> H["S8 E2E und DAST"]
  H --> I{"S9 Manuelle Freigabe"}
  I --> J["S10 Deploy Production"]
  J --> K["S11 Smoke-Test"]
  K -->|"Fehler"| L["S12 Rollback"]
```

| Stufe | Workflow / Job | Inhalt | Gate | Artefakte |
|---|---|---|---|---|
| S1 | `ci.yml` / `lint` | Linting, Formatierung, Typprüfung Backend und Frontend; Lint für Workflows, Dockerfiles, Compose | Pflicht-Check | Berichte |
| S2 | `ci.yml` / `unit` | Unit-Tests inkl. deterministischer Security-Fixtures | Pflicht-Check | Testbericht, Coverage |
| S3 | `ci.yml` / `integration` | echte PostgreSQL-Instanz als Service-Container mit RLS und getrennten Rollen, Fake Provider, Test-OIDC; T03, T05, T06 | Pflicht-Check | Testbericht |
| S4 | `ci.yml` / `scan` | Abhängigkeitsprüfung, Secret-Scan (inkl. Historie), SAST, Lizenzprüfung, SBOM, IaC-/Compose-Policy-Check (Abschnitt 5.4) | blockiert bei kritischen/hohen Findings (§11 SEC-01 «Pipeline blockiert Findings») | SBOM, Scan-Berichte |
| S5 | `ci.yml` / `stack` | Images bauen (ohne Push bei Forks), kompletten Compose-Stack starten, T07/T08-Canary- und Egress-Tests, Image-Scan | Pflicht-Check | Canary-Bericht |
| S6 | `release-candidate.yml` / `build-sign` | reproduzierbarer Build mit gepinnten Basis-Digests, Push per Digest, SBOM, Signatur mit kurzlebigen Schlüsseln über GitHub-OIDC `[Q36]`, Build-Provenance-Attestierung `[Q34]` | nur auf `main`/Tags; `id-token: write` nur in diesem Job | Digest-Liste, SBOM, Signaturen, Attestierungen |
| S7 | `release-candidate.yml` / `deploy-staging` | signiertes Release-Manifest für Staging veröffentlichen; Staging-Host holt es ab, prüft Signatur und Identität, führt Expand-Migrationen aus | Environment `staging` | Deploy-Protokoll |
| S8 | `release-candidate.yml` / `e2e-dast` | E2E gegen Staging, DAST, Smoke der Egress- und Canary-Alarme | Pflicht für Release | E2E-/DAST-Bericht |
| S9 | `release.yml` / Freigabe | Environment `production` mit Required Reviewers und «Prevent self-review» `[Q33]`; Prüfung der Release-Gate-Checkliste (Abschnitt 14) | manuell, Vier-Augen | Freigabeprotokoll |
| S10 | `release.yml` / `deploy-production` | Release-Manifest für Production veröffentlichen; Host prüft Signatur, Operator bestätigt auf dem Host | manuell | Deploy-Protokoll |
| S11 | `release.yml` / `smoke` | synthetische Transaktion über die echte Kette mit Monitoring-Servicekonto | automatisch | Smoke-Bericht |
| S12 | Rollback | vorheriges Manifest (Digest-Satz) aktivieren; möglich, weil Migrationen expand/contract sind (§08 CI/CD) | automatisch bei Smoke-Fehler, sonst Runbook RB-06 | Rollback-Protokoll |

Stand R0 (SEC-01): S4 ist ohne IaC-/Compose-Policy als vier Jobs in `ci.yml` umgesetzt (`secret-scan`, `dependency-audit`, `sbom-licenses`, `sast`); Werkzeuge, Schwellen, Ausnahmen und Selbsttests beschreibt [lieferketten-gate.md](lieferketten-gate.md).

Zusätzliche Workflows: `nightly.yml` (Restore-Test des Verfahrens in ephemerer Umgebung mit synthetischen Daten und Restore-Protokoll, erneuter Image-/Abhängigkeits-Scan; die Prüfung der echten Produktions-Backups läuft nicht in GitHub, siehe Abschnitt 10), `onprem-bundle.yml` (Abschnitt 15, inkl. T15 in netzisoliertem Job), Abhängigkeits- und Digest-Updates als automatische Pull Requests.

### 8.2 Deploy-Modell und Sicherheit der Pipeline

- **Pull statt Push:** GitHub erhält weder Netzwerkzugang noch Zugangsdaten zu Staging oder Production. Die Pipeline veröffentlicht ein signiertes Release-Manifest (Liste der Image-Digests plus Migrationsstand); ein kleiner Deploy-Dienst auf dem Host holt es ab, prüft Signatur und erwartete Signatur-Identität (Repository, Workflow, Ref) und wendet es an. Damit hat kein CI-Token und kein automatisierter Agent Produktionsrechte (§08 «Keine KI-Agenten mit unbeschränkten Produktionsrechten»). Grenze des Modells: Die Signatur belegt die Herkunft aus dem Workflow auf `main`, nicht die inhaltliche Prüfung. Wer Branch-Schutz und Workflows des Repos kontrolliert, kann ein gültig signiertes Manifest erzeugen; Staging übernimmt es automatisch. Für Production bleibt deshalb die Bestätigung durch den Operator auf dem Host (S10) eine eigenständige, von GitHub unabhängige Kontrolle, und der Schutz der Administratorkonten des Repos (MFA, Regeln auch für Administratoren) ist Teil der Produktionssicherheit.
- **Öffentliches Repo:** Pull Requests aus Forks erhalten keine Secrets. `pull_request_target` wird nicht verwendet; GitHub rät davon ab, diesen Trigger mit nicht vertrauenswürdigem Code zu kombinieren `[Q35]`. Aktionen Dritter werden auf vollständige Commit-SHA gepinnt `[Q35]`. Standard-`permissions` sind `read`.
- **Keine selbst gehosteten Runner für PRs:** GitHub hält fest, dass selbst gehostete Runner für öffentliche Repositories fast nie verwendet werden sollten `[Q35]`. GPU-abhängige Tests (T16–T20, Modellbenchmark) laufen deshalb nicht in der PR-Pipeline, sondern als manuell ausgelöster Lauf auf einem vertrauenswürdigen GPU-System ausschliesslich für `main`; die Evidenz wird als Artefakt abgelegt (GAP-INF-11). Das GPU-System wird dabei nicht als Runner am öffentlichen Repo registriert, denn ein registrierter Runner wäre auch für Workflows aus Pull Requests ansprechbar. Der Lauf startet ausserhalb von GitHub Actions (Skript auf dem GPU-System gegen einen festen Commit von `main`) oder über einen Runner, der nur einem privaten Betriebs-Repo zugeordnet ist.
- **Attestierungen:** Bei öffentlichen Repositories werden Attestierungen über die öffentliche Sigstore-Instanz erzeugt und in ein öffentlich lesbares Transparenzlog geschrieben `[Q34]`. Das ist für ein öffentliches Repo unkritisch, wäre aber bei einem privaten Betriebs-Repo zu beachten. Attestierungen lassen sich laut GitHub auch offline prüfen; dazu werden das Attestierungs-Bundle und die Vertrauensanker («trusted roots») vorab heruntergeladen `[Q34]`. Das wird für Variante B genutzt und im Offline-Test nachgewiesen (Abschnitt 15).
- **Environments:** Schutzregeln (Required Reviewers) sind bei öffentlichen Repositories in allen aktuellen GitHub-Plänen verfügbar; bei Umwandlung in ein privates Repo auf einem Free-Plan entfallen sie `[Q33]`.

### 8.3 Empfehlung Branch-Schutz

`main` ist geschützt: Änderungen nur über Pull Request; mindestens ein unabhängiges Review, für Pfade mit Sicherheitsrelevanz (`packages/privacy`, `infra/`, `.github/`, `migrations/`) zusätzlich Security-Review über CODEOWNERS; alle Pflicht-Checks S1–S5 grün und Branch aktuell; aufgelöste Review-Kommentare; lineare Historie; kein Force-Push, kein Löschen; Regeln gelten auch für Administratoren; signierte Commits empfohlen; Release-Tags `v*` nur durch die Release-Rolle. Bei einem Zwei-Personen-Team ist die Unabhängigkeit des Reviews organisatorisch zu sichern (Abschnitt 19, E-07).

## 9. Secret-Management

### 9.1 Secret-Klassen und Injection

| Klasse | Beispiele | Ablage | Injection |
|---|---|---|---|
| S-A Mandantengebunden, zur Laufzeit geschrieben | Provider-API-Schlüssel (`provider_configs.secret_ref`, §05) | Secret Store (Optionen unten), write-only über die Control Plane (§06) | nur der Router-Prozess entpackt bei Bedarf; nie in Logs oder Antworten |
| S-B Plattform, statisch | DB-Passwörter je Rolle (App, Migration, Audit-Schreiber, Maintenance, Backup; §05), API-Key-Pepper (§04), Session-/CSRF-Schlüssel, OIDC-Client-Secret, Valkey-Passwort | verschlüsselt im privaten Betriebs-Repo oder im KMS/Secret Store | Dateien in einem tmpfs des Hosts, eingebunden als Compose-Secrets; keine Umgebungsvariablen |
| S-C Infrastruktur | TLS-Schlüssel, Backup-Schlüssel, SSH-Zugänge, IaC-State-Schlüssel | KMS bzw. Hardware-Token für Personen | durch Konfigurationsmanagement; SSH nur mit Hardware-gestützten Schlüsseln (ANNAHME) |
| S-D Build | Signatur | keine langlebigen Schlüssel (OIDC-basierte Signatur) | entfällt |

Dateien statt Umgebungsvariablen, weil Umgebungsvariablen in Prozesslisten, Inspektionsausgaben und Absturzberichten auftauchen können.

### 9.2 Optionen für KMS / Secret Store (Entscheid ADR-007)

| Option | Beschreibung | Eignung |
|---|---|---|
| K1 Envelope-Verschlüsselung mit KMS des Hosters | Datenschlüssel je Secret, eingepackt durch einen KMS-Schlüssel; Chiffrat in einer eigenen Tabelle; nur der Router darf beim KMS entpacken | tiefer Betriebsaufwand für Variante A; setzt KMS am Standort voraus (bei Exoscale als Produkt gelistet `[Q4]` `[Q7]`) |
| K2 OpenBao selbst betrieben | quelloffener Vault-Fork unter dem Dach der Linux Foundation (OpenSSF) `[Q28]`; KV und Transit | mehr Funktionen (dynamische Zugangsdaten, Audit), aber eigener kritischer Dienst mit Unseal, Backup, Upgrades |
| K3 Lokale Envelope-Verschlüsselung ohne Zusatzdienst | Hauptschlüssel aus kundenseitigem Secret oder hardwaregebunden | Variante B offline; Schlüsselverwahrung beim Kunden |
| K4 Secret-Manager eines Hyperscalers | verwalteter Dienst | nur falls ADR-004 einen Hyperscaler wählt |

Empfehlung: K1 für Variante A, K3 für Variante B, beide hinter demselben internen Port, damit K2 später ohne Codeänderung im Kern möglich ist.

Zwei Punkte sind im ADR zur Egress-Architektur (E-03) zusammen mit ADR-007 zu entscheiden:

- **Lesepfad des Chiffrats:** Der Router hängt in der Referenztopologie nicht am Netz `data`. Entweder (a) er erhält eine eigene, nur lesende DB-Rolle und einen eigenen Netzpfad zur Datenbank (Fluss F14), oder (b) das Gateway übergibt je Anfrage das eingepackte Chiffrat zusammen mit der Routenreferenz, und der Router entpackt es über das KMS. In (b) kann die App-Rolle das Chiffrat lesen, aber nicht entpacken; in (a) bestimmt der Router Endpunkt und Schlüssel selbst aus der Datenbank, was die Wirkung eines kompromittierten Gateways auf die Zielwahl begrenzt.
- **KMS in der fail-closed-Kette:** Jeder Entpackvorgang hängt an der Erreichbarkeit des KMS. Hält der Router entpackte Schlüssel nur kurz im Arbeitsspeicher (Startwert 5 Minuten, ANNAHME), überbrückt er kurze Störungen; fällt das KMS länger aus, steht die externe Route. Der Widerruf eines Provider-Schlüssels (RB-03) muss diesen Zwischenspeicher sofort leeren.

### 9.3 Rotation

| Secret | Intervall (ANNAHME, vertraglich abstimmen) | Verfahren |
|---|---|---|
| Provider-Schlüssel | durch Mandant; sofort bei Verdacht | neuer Schlüssel write-only, alter Eintrag wird ungültig; RB-03 |
| API-Key-Pepper | jährlich und bei Verdacht | versionierter Pepper mit Überlappung; erfordert ein Versionsfeld am Schlüssel-Datensatz (GAP-INF-08) |
| DB-Passwörter | 90 Tage und bei Personalwechsel | zweites Passwort bzw. Zwillingsrolle, rollierender Neustart |
| Session-/CSRF-Schlüssel | 30 Tage | Schlüsselring mit Überlappung |
| TLS-Zertifikate | automatisch | ACME in Variante A (Client auf Host-Ebene, Egress-Klasse E3; das Challenge-Verfahren ist im Spike festzulegen, weil nur 443/tcp öffentlich ist und der Ingress-Container keine ausgehenden Verbindungen aufbaut); Kunden-PKI in Variante B |
| Backup-Schlüssel | jährlich | alte Schlüssel bis Ablauf der Backup-Retention (30 Tage, §05) aufbewahren; Hinterlegung gemäss Abschnitt 10 |
| Zugänge von Personen | bei Rollenwechsel sofort | Entzug in IdP, VPN, Hoster-Konto, GitHub |

Die Rotation wird vor jedem Release in Staging geübt und protokolliert (Release Gate «Secret-Rotation», §08; T12).

## 10. Backup und Restore

- **Umfang:** PostgreSQL (einziger persistenter Zustand; enthält keine Textpayloads, §05). Valkey wird nicht gesichert. Konfiguration liegt in Git, Images und Modelle sind über Digests reproduzierbar. KMS-Schlüssel müssen unabhängig vom Datenbank-Backup verfügbar bleiben.
- **Verfahren Variante A:** kontinuierliche WAL-Archivierung mit Point-in-Time-Recovery (Dienst des Hosters oder selbst betrieben). Zusätzlich ein clientseitig verschlüsselter logischer Dump an einen zweiten Schweizer Standort als anbieterunabhängige Rückfallebene, mindestens alle 12 Stunden (ANNAHME). Ein nur täglicher Dump hielte RPO ≤ 24 h nicht sicher ein: Der schlechteste Fall ist Intervall plus Dauer von Dump und Übertragung, und ein einziger fehlgeschlagener Lauf verdoppelt den Abstand. Mit 12 Stunden liegt der schlechteste Fall bei Ausfall der WAL-Kette bei gut 12 Stunden; ein fehlgeschlagener Lauf wird alarmiert (Abschnitt 11.4) und nachgeholt, bevor der Abstand zum letzten gültigen Dump 24 Stunden erreicht.
- **Selbst betriebene Variante:** pgBackRest; aktuelle stabile Version laut Projektseite 2.60.1 (16.11.2026) `[Q26]`. Das Projekt meldete am 04.10.2026, dass Versionen vor 2.59.3 unter bestimmten Fehlerbedingungen schwache Verschlüsselungs-Subkeys erzeugen konnten `[Q26]`; es wird daher mindestens 2.59.3 vorausgesetzt, und die Stanza wird ausschliesslich mit einer korrigierten Version angelegt.
- **Verfahren Variante B:** verschlüsselter Dump auf ein Kundenziel, mindestens alle 12 Stunden (ANNAHME, Begründung wie oben); WAL-Archivierung optional. Ohne WAL-Archivierung ist der Datenverlust im Schadenfall bis zu ein Dump-Intervall gross; das ist im Betriebsmodell der Variante B auszuweisen (GAP-INF-13).
- **Verschlüsselung und Aufbewahrung:** verschlüsselt mit KMS-gestütztem Schlüssel (§04), Aufbewahrung 30 Tage (§05), danach Löschung. Damit verlassen gelöschte Mandantendaten die Backups spätestens nach 30 Tagen. Das gilt nur, wenn auch die Backups eines verwalteten Datenbankdienstes und allfällige VM- oder Volume-Snapshots höchstens 30 Tage aufbewahrt werden; die Aufbewahrungsdauer solcher Dienste ist planabhängig und vor dem Entscheid zu prüfen (Abschnitt 7).
- **Schlüsselhinterlegung:** Der Schlüssel für die clientseitig verschlüsselten Dumps wird zusätzlich offline hinterlegt (zwei Personen, getrennt vom Hoster-Konto). Ohne diesen Schlüssel sind die Dumps wertlos; die Recovery-Übung verwendet deshalb den hinterlegten Schlüssel und nicht die Kopie auf dem Backup-Host.
- **Prüfung der echten Backups:** Der nächtliche Test in der Pipeline prüft das Verfahren mit synthetischen Daten, nicht die Produktions-Backups. Diese werden innerhalb der Produktionszone geprüft: Integritätsprüfung nach jedem Lauf und mindestens monatlich sowie vor jedem Release eine Test-Wiederherstellung in eine kurzlebige Instanz im Produktionskonto, die danach gelöscht wird (ANNAHME zum Intervall). Eine Kopie in tiefere Umgebungen findet nicht statt (OPS-INF-09).
- **RTO ≤ 4 h:** Neuaufbau aus IaC, Restore, Abgleich, Smoke-Test. Der Wert ist ein Ziel und wird in der Recovery-Übung gemessen (§12 «Recovery-Übung»). Er setzt voraus, dass zwei berechtigte Personen erreichbar sind (Schritt 7) und dass ein Ersatzhost, bei Ausfall der Inferenz ein GPU-Host, innert dieser Zeit bereitsteht. Mit Supportzeiten nach Option (a) aus E-06 gilt der Wert nur innerhalb der Supportzeiten; das ist vertraglich so zu benennen (GAP-INF-06).

**Restore-Ablauf mit Abgleich (RB-05):**

1. Data Plane in den Wartungsmodus (alle Anfragen blockiert; fail closed).
2. Wiederherstellung auf den spätestmöglichen konsistenten Zeitpunkt in eine neue Instanz.
3. **Löschabgleich:** alle Löschaufträge, die nach dem Wiederherstellungszeitpunkt abgeschlossen wurden, erneut ausführen. Dazu braucht es ein Löschjournal ausserhalb der wiederhergestellten Datenbank (nur IDs, Zeitpunkt, Umfang), denn die Tabelle `deletion_jobs` wird selbst zurückgesetzt (GAP-INF-03). Das Journal wird synchron mit dem jeweiligen Vorgang geschrieben, liegt an einem anderen Ort als die Datenbank und ihre Backups, wird mindestens so lange aufbewahrt wie die Backups (30 Tage) und danach gelöscht, weil es selbst Mandantenbezug hat.
4. **Widerrufsabgleich:** nach dem Zeitpunkt widerrufene API-Keys, deaktivierte Provider-Konfigurationen, gesperrte Mandanten und zurückgenommene Policy-Aktivierungen erneut anwenden (gleiches Journalprinzip). Auch jede andere Policy-Aktivierung nach dem Zeitpunkt wird im Journal vermerkt: Eine nach dem Wiederherstellungszeitpunkt aktivierte Verschärfung ginge sonst verloren, und es gälte wieder die ältere, lockerere Version. Weil das Journal nur IDs enthält und die Policy-Definition selbst fehlen kann, bleibt die externe Route betroffener Mandanten gesperrt, bis ein berechtigter Policy-Admin den Stand bestätigt oder neu aktiviert hat.
5. Retention-Job ausführen (zeitbasiert, deterministisch), Zähler und Budgets aus `usage_daily` neu aufbauen. Audit- und Nutzungsdaten zwischen Wiederherstellungszeitpunkt und Ausfall fehlen danach; die Lücke wird mit Zeitraum im Restore-Protokoll und als Admin-Ereignis festgehalten, und betroffene Mandanten werden informiert.
6. Prüfungen: RLS aktiv und erzwungen, Rollenrechte, Stichprobe Cross-Tenant-Test, Integritätscheck des Audits.
7. Freigabe durch zwei Personen, Data Plane öffnen, Restore-Protokoll ablegen.

Das Restore-Verfahren wird nächtlich automatisiert in einer ephemeren Umgebung mit synthetischen Daten geprüft und vor jedem Release mit Protokoll nachgewiesen (Release Gate «Restore-Protokoll»; T12). Der Nachweis umfasst den Lösch- und Widerrufsabgleich aus den Schritten 3 und 4, nicht nur das Einspielen der Daten.

## 11. Observability und Alarmierung

### 11.1 Grundsätze

Erlaubt ist nur, was auf der Allowlist steht (§04 Audit: `request_id`, `tenant_id`, pseudonymer `actor_id`, Zeit, `policy_version`, `action`, Kategorienzählung, `route`, `status`, `latency`, Tokens/Kosten). Diese Liste ist die Obergrenze und gilt in vollem Umfang nur für das Audit in der Datenbank. Metriken und Betriebslogs verwenden eine engere Teilmenge: keine Akteur-Kennung und in Metriken auch keine Mandanten-Kennung (Abschnitt 11.2); Betriebslogs führen `request_id` und höchstens die `tenant_id` als UUID. Technische Umsetzung: ein zentrales Metrik- und Logmodul mit typisierten, aufzählbaren Labelwerten; freie Zeichenketten als Labelwert sind nicht möglich. Im MVP wird kein verteiltes Tracing exportiert; die Korrelation erfolgt über `request_id` in strukturierten Logs. Wird OpenTelemetry später aktiviert, dann ohne Auto-Instrumentierung von HTTP-Bodies, Headern und SQL-Parametern und ohne Baggage-Weitergabe (§08 «Trace baggage/HTTP auto-instrumentation prüfen»).

### 11.2 Metrikkatalog (Allowlist)

| Metrik (§08) | Name (Vorschlag) | Erlaubte Labels |
|---|---|---|
| RPS | `gateway_http_requests_total` | `route_template`, `method`, `status_class` |
| p95 | `gateway_request_duration_seconds` (Histogramm) | `route_template`, `phase` (auth, detect, transform, provider, output, audit) |
| Blockrate | `gateway_privacy_decisions_total` | `decision` (block, redact, pseudonymize, allow), `route_kind` (external, local) |
| Kategorien | `gateway_privacy_category_total` | `category` (Enum aus §03), `action` |
| Detector-Timeouts | `gateway_detector_requests_total`, `gateway_detector_duration_seconds`, `gateway_detector_queue_depth` | `outcome` (ok, timeout, schema_error, truncated, unavailable) |
| Providerstatus | `gateway_provider_requests_total`, `gateway_provider_circuit_open` | `adapter_type`, `outcome` |
| DB-Pool | `gateway_db_pool_in_use`, `gateway_db_pool_wait_seconds` | `pool` (app, audit) |
| Budget | `gateway_budget_alerts_total`, `gateway_ratelimit_rejections_total` | `level` (warn, exhausted), `limit_kind` |
| Auditfehler | `gateway_audit_write_failures_total` | `stage` (start, end) |
| Egress | `egress_proxy_denied_total`, Firewall-Drop-Zähler | `source_zone` |
| Betrieb | `gateway_build_info`, Backup-Alter, Zertifikatsablauf, Zeitabweichung, Swap-Status | `version`, `job` |

**Verbotene Labels (Metriken) und Felder (Betriebslogs):** jeder Wert aus Prompt, Antwort oder Treffer; Prompt-Hashes; Benutzer-, Akteur- oder Servicekonto-IDs (der pseudonyme `actor_id` gehört ausschliesslich ins Audit); E-Mail; IP-Adresse (zur Auswertung von Angriffen siehe GAP-INF-17); User-Agent; API-Key-Präfix; Mandantenname oder -slug; frei benannte Modell-Aliase, Policy- oder Teamnamen; roher URL-Pfad und Querystring; Header; Fehler- und Exception-Texte; Provider-Fehlertexte.

Mandantenbezug: Standardmässig trägt keine Metrik ein Mandanten-Label. Mandantenbezogene Auswertungen kommen aus der Datenbank (`usage_daily`, `request_events`) über die autorisierte Control Plane. Das begrenzt die Kardinalität und verhindert, dass das Monitoring zu einem zweiten Auditspeicher mit schwächeren Zugriffsregeln wird (ANNAHME; Abstimmung mit Privacy-Track).

### 11.3 Logs

Strukturierte Logs mit Feld-Allowlist. Zu deaktivieren bzw. zu prüfen: Zugriffslogs nur mit Routen-Template; Validierungsfehler ohne Eingabewerte; SQL-Logging ohne Parameter; keine Debug-Level in Production; Inferenz-Runtime ohne Prompt-/Antwort-Logs (Nachweis T19; falls die Runtime das nicht zusichern kann, wird ihr Log-Treiber auf «keine Ausgabe» gestellt und nur über Metriken beobachtet). Aufbewahrung der Betriebslogs 30 Tage (ANNAHME), begrenzt nach Grösse und Zeit.

### 11.4 Alarmierung

| Alarm | Bedingung (Startwert, ANNAHME) | Stufe |
|---|---|---|
| Privacy Engine ausgefallen (§08) | Inferenz nicht bereit oder Fehlerquote `outcome != ok` > 5 % über 5 min | Pager |
| Auditfehler (§08) | `stage="end"` > 0 oder `stage="start"` anhaltend | Pager |
| Unerwarteter Egress (§08) | jede Ablehnung am Egress-Proxy oder Firewall-Drop aus Z2–Z5 | Pager |
| Ungewöhnliche Kosten (§08) | Budget-Warnstufe erreicht; Token-Rate deutlich über gleitendem Mittel | Ticket, bei Erschöpfung Pager |
| Verfügbarkeit | synthetische Transaktion von ausserhalb schlägt zweimal in Folge fehl | Pager |
| Backup | letzter erfolgreicher Dump älter als 13 h (Intervall 12 h, Abschnitt 10); WAL-Archivierung im Rückstand; Integritätsprüfung oder nächtlicher Restore-Test fehlgeschlagen | Ticket; Pager, sobald der letzte gültige Dump älter als 20 h ist |
| Überwachung ausgefallen | Lebenszeichen des Alarmsystems bleibt bei der externen Gegenstelle aus (Totmann-Prinzip); Scrape-Ziele nicht erreichbar | Pager |
| Härtung verletzt | Swap aktiv, Core-Dump gefunden, Zeitabweichung über Schwelle, Zertifikat läuft in < 14 Tagen ab | Ticket |
| Kapazität | DB-Pool gesättigt, Warteschlange Inferenz dauerhaft gefüllt, Platte > 80 % | Ticket |

Alarmtexte enthalten nur Alarmname, Umgebung und Zähler, keine Mandantennamen. Der Versand an Personen erfordert einen Ausgang der Klasse E3 und gegebenenfalls einen externen Dienst (Abschnitt 19, E-08). «Pager» bezeichnet die sofortige Zustellung; die Reaktionszeit richtet sich nach den Supportzeiten (E-06). Die Schutzwirkung darf deshalb nicht von einer menschlichen Reaktion abhängen: Bei Ausfall der Privacy Engine, Auditfehlern und abgelehntem Egress blockiert das System selbst (fail closed), der Alarm dient der Behebung und der Beurteilung als Vorfall. Die Zeile «Überwachung ausgefallen» deckt den Fall ab, dass die Management-Zone selbst ausfällt und sonst kein Alarm mehr ausgelöst würde. Die externe Verfügbarkeitsmessung braucht einen definierten Prüfpfad, weil die Health-Endpunkte laut §06 intern sind (GAP-INF-06).

## 12. Betriebshärtung «keine Rohtexte»

| Thema | Massnahme | Prüfung |
|---|---|---|
| Swap (§02 Lifecycle 8) | kein Swap-Gerät, kein zram/zswap, Ruhezustand deaktiviert; `memswap_limit` = `mem_limit` je Container | Metrik Swap-Status, Alarm |
| Core-Dumps (§02 Lifecycle 8) | `kernel.core_pattern=\|/bin/false`, `fs.suid_dumpable=0`; systemd-coredump mit `Storage=none` und `ProcessSizeMax=0` (sonst wird der Dump zunächst auf Platte geschrieben `[Q38]`); `ulimits core: 0`; keine Crash-Reporter, kein kdump | Canary im «crash path» (T08) |
| Reverse Proxy | kein Body-Logging; Logformat ohne Body, Querystring, Cookies und Authorization; keine Platten-Pufferung: bei nginx wird ein Request-Body, der grösser als der Puffer ist, in eine temporäre Datei geschrieben `[Q37]`, daher Puffergrösse ≥ Body-Limit (64 KiB) und Antwort-Pufferung nur im RAM | T08 mit echten Requests |
| TLS-Terminierung | ausschliesslich im eigenen Ingress; keine TLS-terminierenden Dienste Dritter (CDN, WAF, Load Balancer) im Rohtextpfad; Load Balancer des Hosters nur auf Transportebene | Netzwerkdiagramm im Release Gate |
| WAF (§08 Baseline) | falls eingesetzt: selbst betrieben, ohne Body-Audit-Logs; sonst Rate-Limit und strikte Schema-Prüfung im Gateway | T08 |
| Log-Pipelines | Journal mit Grössen- und Zeitlimit; Weiterleitung nur mit Feld-Allowlist; keine externen Log-, Fehler- oder APM-Dienste | T08, T19 |
| Interner Transport | Gateway → Inferenz über Host-Grenzen verschlüsselt (OPS-INF-11) | Mitschnitt-Test in Staging |
| Inferenzdienst | Modell-Volume read-only, kein beschreibbares Volume, keine persistenten Prompt-/KV-Caches (§08), nur tmpfs | T18, T19 |
| Datenträger | Verschlüsselung ruhender Daten für alle Volumes; VM-Snapshots ohne Arbeitsspeicherabbild | IaC-Review |
| Betriebswerkzeuge | keine Paketmitschnitte und Speicherabbilder ausserhalb eines protokollierten Break-Glass-Verfahrens (RB-12) | Prozess |
| Zeit/NTP | UTC; Zeitsynchronisation mit mehreren Quellen (Variante B: Kunden-NTP); Alarm bei Abweichung; relevant für Token-Gültigkeit (§04) und Audit-Zeitstempel | Metrik Zeitabweichung |
| Patch-Management | automatische Sicherheitsupdates des Betriebssystems, zuerst Staging; Kernel, GPU-Treiber und Container-Runtime gepinnt und nur geplant aktualisiert (ein automatisches Update der Runtime kann laufende Container neu starten und, wie in Abschnitt 5.3 beschrieben, das Firewall-Verhalten ändern); wöchentlicher Neuaufbau der Images mit Digest-Update per Pull Request; Fristen (ANNAHME): kritisch 72 h, hoch 7 Tage, mittel 30 Tage | Patch-Stand als Metrik |

Restrisiken, die Software und Betrieb nicht ausschliessen: Speicherresiduen in RAM und GPU-Speicher (§08 Local AI Deployment), Zugriff des Infrastrukturbetreibers auf den Arbeitsspeicher einer VM, Live-Migration durch den Hoster. Diese sind im Datenflussdiagramm und in den TOM auszuweisen (§02 Trust Boundaries: «Bei kompromittiertem Host kann Software allein keine Vertraulichkeit garantieren»).

## 13. Runbooks

Ablage unter `docs/runbooks/` (§12). RB-01 bis RB-07 sind von §08 gefordert, die übrigen sind Ergänzungsvorschläge.

| ID | Runbook | Kurzbeschreibung |
|---|---|---|
| RB-01 | Provider deaktivieren | Route und Provider-Konfiguration sperren, Allowlist-Eintrag am Egress-Proxy entfernen, Wirkung mit synthetischer Anfrage prüfen, Mandanten informieren |
| RB-02 | Tenant sperren | Mandantenstatus setzen, API-Keys und Sitzungen ungültig machen, Zähler prüfen, Audit-Eintrag, Kommunikation |
| RB-03 | Schlüssel rotieren | je Secret-Klasse (Abschnitt 9.3): Vorbereitung, Überlappung, Umschaltung, Nachweis, Rückfall |
| RB-04 | RLS-Incident | Data Plane stoppen, Umfang über Metadaten bestimmen, RLS-Konfiguration und Rollen prüfen, Cross-Tenant-Tests, Übergabe an RB-07 |
| RB-05 | Restore | Ablauf gemäss Abschnitt 10 inkl. Lösch- und Widerrufsabgleich |
| RB-06 | Upgrade und Rollback | Expand-Migration, Deploy per Digest, Smoke, Rollback auf vorheriges Manifest, Contract-Migration erst im Folgerelease |
| RB-07 | Datenschutzvorfall | Route abschalten, Schlüssel widerrufen, Metadaten sichern, Umfang und Empfänger ermitteln, Kundeninformation gemäss Vertrag; keine nachträgliche Rohtextsammlung (§04 Incident Response) |
| RB-08 | Inferenz-Ausfall | fail closed bestätigen, GPU-/Treiberzustand prüfen, Neustart, Ersatzhost, Kommunikation |
| RB-09 | Unerwarteter Egress | Quelle isolieren, Verbindung und Ziel bestimmen, Allowlist und Firewall prüfen, Eskalation an RB-07 |
| RB-10 | Auditfehler | Data Plane für externe Route sperren, Ursache DB/Rolle/Speicher, Start-Ereignisse abgleichen (§04, T14) |
| RB-11 | Modellwechsel | Freigabeprozess T20, Artefakt-Digest prüfen, Umschaltung in Staging, Rollback auf vorheriges Modell |
| RB-12 | Break-Glass-Zugriff | befristete Freigabe, Vier-Augen, Protokoll, Nachkontrolle; keine Rohtexte |
| RB-13 | Offboarding/Löschung | Löschauftrag, Löschjournal, Bestätigung an den Kunden, Ablauf der Backup-Retention |
| RB-14 | On-Prem-Offline-Upgrade | Vorprüfung, Backup, Bundle verifizieren, Upgrade, Smoke, Rollback |

## 14. Release-Gate-Checkliste (§08)

| Nr. | Nachweis | Evidenz | Verantwortliche Rolle |
|---|---|---|---|
| RG-01 | Netzwerkdiagramm aktuell | Diagramme Abschnitt 3 und Flussmatrix, abgeglichen mit IaC | Platform Engineer |
| RG-02 | IaC-Review | freigegebener Pull Request mit Plan-Ausgabe | Tech Lead, Security Engineer |
| RG-03 | Region-/Subprozessor-Liste | Liste inkl. Hoster, Backup-Standort, Alarmdienst, IdP, LLM-Provider | Privacy Owner |
| RG-04 | Restore-Protokoll | Protokoll des letzten Restore-Tests mit gemessener Dauer | Platform Engineer |
| RG-05 | Security Scan | Berichte S4/S5/S8 ohne offene kritische/hohe Findings | Security Engineer |
| RG-06 | Pentest-Fixliste | Findings mit Status und Nachtest | Security Engineer |
| RG-07 | Secret-Rotation | Protokoll der Rotationsübung in Staging | Platform Engineer |
| RG-08 | Incident-Kontakte | benannte Rollen und Kanal, Erreichbarkeit geprüft | Owner LeLu KLG |
| RG-09 | Rollback | Protokoll eines geübten Rollbacks in Staging | Platform Engineer |
| RG-10 | Testnachweis | T01–T14, T16–T20 bestanden (§10 Release Gates) | QA Engineer |
| RG-11 | On-Prem: Offline-Installations- und Upgrade-Test | Protokoll T15 aus netzisoliertem Lauf | Platform Engineer |
| RG-12 | On-Prem: SBOM für Kunden | SBOM je Image und Gesamt-SBOM im Bundle | Supply-Chain-Analyst |
| RG-13 | Härtungsnachweis «keine Rohtexte» (Ergänzung) | Canary-Bericht T08/T19, Swap-/Core-Dump-Status | Security Engineer |

Evidenz liegt im Repo, sofern sie keine vertraulichen Angaben enthält; umgebungsspezifische Protokolle liegen im privaten Betriebs-Repo (§10: «Testberichte und Evidence im Repo, keine Rohdaten»).

## 15. On-Prem-Paketierung (Variante B)

**Bundle-Inhalt (je Release, versioniert):**

- Container-Images als OCI-Archive, referenziert über Digests.
- Compose-Dateien, Konfigurationsvorlagen, Installations- und Upgrade-Werkzeug (`gatewayctl`, Arbeitstitel), Migrationen.
- SBOM je Image und Gesamt-SBOM (maschinenlesbar), Lizenzhinweise Dritter.
- Signaturen und Attestierungen für die Offline-Prüfung, Prüfsummendatei mit Signatur. Der Vertrauensanker (Trusted Root bzw. öffentlicher Schlüssel und erwartete Signatur-Identität) wird dem Kunden einmalig auf einem getrennten Weg übergeben und nicht dem Bundle entnommen; ein ausgetauschtes Bundle könnte sonst seinen eigenen Anker mitbringen. Ein Wechsel des Ankers ist ein eigener, angekündigter Vorgang.
- Modell-Artefakte als getrenntes Bundle mit Manifest (Name, Quelle, Revision, SHA-256, Lizenz, Freigabevermerk; §08 Local AI Deployment). Kein Download zur Laufzeit (§03).
- Runbooks RB-05, RB-06, RB-14, Kompatibilitätsmatrix, Versionshinweise.

**Offline-Installation:** Bundle auf internem Weg übertragen → Prüfsummen und Signaturen offline prüfen → Vorprüfung (Betriebssystem, Runtime, GPU-Treiber, Plattenplatz, Zeit, Swap/Core-Dump-Status) → Images laden → Secrets und Zertifikate des Kunden einbinden → Migrationen → Start → Smoke-Test mit synthetischem Text → Abnahmeprotokoll.

**Offline-Upgrade:** Vorprüfung des Upgrade-Pfads → Backup → neue Images laden → Expand-Migration → Umschaltung → Smoke → bei Fehler Rollback auf vorherige Digests; Contract-Migration erst mit dem Folgerelease.

**Grundsätze:** kein Lizenz-Heartbeat, keine Telemetrie, keine automatische Update-Suche (§08). Supportfälle über ein vom Kunden ausgelöstes Diagnosepaket mit Allowlist (Versionen, Health, Metrik-Schnappschuss), das der Kunde vor der Weitergabe einsehen kann; kein Fernzugriff als Standard (§04 Rollen: Supportzugriff befristet und mit Kundengenehmigung). Der Zählerdienst bleibt im MVP auch in Variante B Teil des Bundles, damit es nur eine getestete Topologie gibt; eine Variante ohne Zusatzdienst (Charter H6) wird erst nach dem Pilot bewertet.

**Nachweis:** Der Workflow `onprem-bundle.yml` installiert das Bundle in einer Umgebung ohne Aussenroute, führt Installation und Upgrade vom Vorgänger-Release aus und prüft, dass kein Verbindungsversuch nach aussen stattfindet (T15, RG-11).

## 16. Betreibbarkeit durch ein sehr kleines Team

**Aufwandstreiber:**

| Treiber | Wirkung | Gegenmassnahme |
|---|---|---|
| GPU-Hosts (Treiber, Kernel, Kontingente) | fragile Updates, einziger Ausfallpunkt bei fail closed | gepinnte Treiber, Staging zuerst, dokumentierter Ersatzhost (RB-08) |
| Datenbankbetrieb | Backup, PITR, Patches, Rollen | verwalteter Dienst, wo die Bedingungen aus Abschnitt 7 erfüllt sind |
| Sicherheits-Patches und Abhängigkeiten | laufender Aufwand | automatische Updates, wöchentliche Rebuilds, automatische Update-PRs |
| Nachweise (Release Gate, Restore, Rotation) | Dokumentationsaufwand | Evidenz als Pipeline-Artefakt statt Handarbeit |
| Erreichbarkeit | 99.5 % monatlich entsprechen rund 3.6 h zulässiger Ausfallzeit je 30 Tage | Supportzeiten und Messfenster festlegen (E-06) |
| Variante B | je Kunde andere Umgebung | enge Kompatibilitätsmatrix, ein Bundle, Vorprüfung im Werkzeug |
| IdP- und Provider-Anbindungen | Abstimmung je Kunde | Checklisten, Verbindungstest mit synthetischem Text (§07) |

**Automatisieren:** Provisionierung und Host-Konfiguration aus IaC, Deploy per signiertem Manifest, Zertifikatserneuerung, nächtlicher Restore-Test, Canary- und Egress-Tests in jeder Pipeline, Alarmierung, Digest-Updates, Prüfung der Härtungsparameter als Metrik.

**Sinnvoll auslagerbar:** Rechenzentrum und Hardware (IaaS statt Colocation), PostgreSQL als verwalteter Dienst (unter den Bedingungen aus E-04), Identity Provider (ADR-002), Objektspeicher für Backups, Alarmzustellung und Bereitschaftsplanung (nur Metadaten), externe Verfügbarkeitsmessung, unabhängiger Pentest (§04).

**Nicht auslagern:** TLS-Terminierung und Inhaltsprüfung im Rohtextpfad, Klassifikation (§02 «Keine Cloud-Klassifizierung»), Log-/Fehler-/APM-Dienste Dritter, Betriebssystem-Administration von Hosts mit Rohtexten im RAM ohne vertragliche Regelung als Unterauftragsbearbeiter.

## 17. Risiken und Lücken der Spezifikation

### 17.1 Risiken

| ID | Risiko | Stufe | Massnahme |
|---|---|---|---|
| RISK-INF-01 | Einzelner Inferenz-Host plus fail closed: Ausfall stoppt die externe Route | hoch | Ersatzhost-Verfahren, Messung der Wiederanlaufzeit, Redundanzentscheid nach Lastmessung (Track «scale») |
| RISK-INF-02 | Inferenz-Runtime protokolliert oder cacht Inhalte | hoch | T18/T19-Canaries, read-only, Log-Treiber-Fallback, Abstimmung mit Track «local-ai» |
| RISK-INF-03 | Zugriff des Infrastrukturbetreibers auf Arbeitsspeicher | mittel | als Restrisiko ausweisen, Vertrags- und Standortprüfung (LEG-01) |
| RISK-INF-04 | Sehr kleines Team: Vertretung, Bereitschaft, Vier-Augen-Prinzip | hoch | Automatisierung, Runbooks, klare Supportzeiten, externe Unterstützung für Reviews |
| RISK-INF-05 | Lieferkette im öffentlichen Repo (Fork-PRs, Aktionen Dritter) | mittel | Regeln aus Abschnitt 8.2 |
| RISK-INF-06 | Restore reaktiviert widerrufene Schlüssel oder gelöschte Daten | hoch | Journal und Abgleich gemäss Abschnitt 10 |
| RISK-INF-07 | GPU-Treiber- oder Kernel-Update bricht die Inferenz | mittel | Pinning, Staging zuerst, Rollback-Image des Hosts |
| RISK-INF-08 | GPU-Kapazität am Schweizer Standort nicht frei verfügbar | mittel | Kontingent vor Entscheid prüfen, zweiter Anbieter als Rückfall |
| RISK-INF-09 | Heterogene On-Prem-Umgebungen | mittel | Kompatibilitätsmatrix, Vorprüfung |
| RISK-INF-10 | Umgehung der Allowlist über DNS oder einen erlaubten Host | mittel | DNS-Sperre für interne Netze, getrennte Listen E1/E2, Alarm |
| RISK-INF-11 | Drift zwischen lokaler und produktiver Topologie | mittel | eine Compose-Definition, Policy-Check in CI |
| RISK-INF-12 | Verwalteter Datenbankdienst: Endpunkt aus dem Internet erreichbar (nur IP-Filter), zusätzlicher Unterauftragnehmer hinter dem Dienst, Aufbewahrung der Dienst-Backups ausserhalb der eigenen Kontrolle | mittel | Prüfpunkte aus Abschnitt 7 vor E-04; bei Nichterfüllung PostgreSQL selbst betreiben |
| RISK-INF-13 | Backups nicht wiederherstellbar (Schlüssel verloren, Kette beschädigt) oder Überwachung fällt unbemerkt aus | hoch | Schlüsselhinterlegung, Prüfung der echten Backups in der Produktionszone, Totmann-Alarm (Abschnitte 10 und 11.4) |

### 17.2 Lücken und Widersprüche (zur Aufnahme ins Gap-Register)

| ID | Lücke / Widerspruch | Spec-Bezug | Vorschlag |
|---|---|---|---|
| GAP-INF-01 | «Egress nur für Router» berücksichtigt weitere notwendige Ausgänge nicht (IdP, KMS, verwaltete Datendienste, Backup, NTP, Updates, Registry, Alarmversand, ACME) | §08 Baseline, §04 | Egress-Klassen E1–E4 verbindlich machen |
| GAP-INF-02 | Router ist Teil des Monolithen; eine Netzregel «nur Router» ist auf Prozessebene nicht durchsetzbar | §02, §08 | Router als eigener Prozess aus demselben Image |
| GAP-INF-03 | Restore «mit erneuter Anwendung von Löschaufträgen»: `deletion_jobs` liegt in derselben Datenbank; Widerrufe und Policy-Aktivierungen nach dem Backup-Zeitpunkt sind nicht geregelt | §05 Retention, §08, T12 | externes Lösch- und Widerrufsjournal, Wartungsmodus bis zum Abgleich; Umgang mit der Audit-Lücke zwischen Wiederherstellungszeitpunkt und Ausfall festlegen |
| GAP-INF-04 | «WAF» am Ingress ohne Aussage zu TLS-Terminierung durch Dritte und zu Body-Logs | §08 Baseline | Abschnitt 12 verbindlich machen |
| GAP-INF-05 | «interne mTLS/Netzwerkisolation nach Deployment» lässt offen, wann intern verschlüsselt wird | §04 | Verschlüsselung zwingend bei Überquerung einer Host-Grenze |
| GAP-INF-06 | Health-Endpunkte intern, aber 99.5 % Verfügbarkeit verlangt externe Messung; Messfenster und Supportzeiten fehlen; RTO 4 h übersteigt das monatliche Ausfallbudget von rund 3.6 h | §06, §08 Ziele | Messmethode, Fenster und Verhältnis RTO/SLO festlegen; klären, ob RTO 4 h rund um die Uhr oder nur innerhalb der Supportzeiten gilt (E-06) |
| GAP-INF-07 | Verfügbarkeitsziel nennt Provider «separat», nicht aber die Inferenz und die übrigen einfach vorhandenen Glieder der Kette (Datenbank, Zählerdienst, Egress-Proxy, KMS), die wegen fail closed massgebend sind | §08 Ziele | Ziel ausdrücklich für die ganze Kette formulieren, Redundanz je Glied entscheiden |
| GAP-INF-08 | Secret Store für Variante B und Pepper-Rotation (fehlendes Versionsfeld bei `api_keys`) nicht spezifiziert; KMS-verschlüsselte Backups bei verwaltetem Datenbankdienst unklar | §04, §05 | ADR-007 erweitern; Datenmodell ergänzen |
| GAP-INF-09 | Audit-Export «in getrennten kontrollierten Speicher»: Ort, Aufbewahrung und Verhältnis zu Löschpflichten fehlen | §04 Audit Tampering, §05 | Speicherort, Retention und Löschweg definieren |
| GAP-INF-10 | «Freigegebenes Registry» für Modelle und Sichtbarkeit der Release-Images nicht definiert | §08 Local AI Deployment | Registry-Typ, Standort, Signatur festlegen |
| GAP-INF-11 | GPU-abhängige Abnahmetests können nicht in einer PR-Pipeline eines öffentlichen Repos laufen | §08 CI/CD, T16–T20 | manuell ausgelöster vertrauenswürdiger Lauf mit Evidenz |
| GAP-INF-12 | Ticket-IDs der Spec (`OPS-01`, `SEC-01`) kollidieren mit den Anforderungspräfixen `OPS-`/`SEC-` | §11, Charter | Namensregel im Backlog klären |
| GAP-INF-13 | Verantwortungsgrenzen in Variante B (Betriebssystem, GPU-Treiber, Patches, Update-Lieferung, Support ohne Telemetrie) fehlen | §08 Varianten | Betriebsmodell und Kompatibilitätsmatrix definieren |
| GAP-INF-14 | Verhalten bei Ausfall des Zählerdienstes nicht definiert; «keine Fail-open-Option» macht ihn verfügbarkeitskritisch | §08 Ziele, §02 Stack | Verhalten festlegen (blockieren), Dienst in Verfügbarkeitsbetrachtung aufnehmen |
| GAP-INF-15 | «Getrennte Netzwerkregeln» für die Admin-Ebene nicht konkretisiert, obwohl Mandanten-Admins in Variante A aus dem Internet kommen | §02 Architekturentscheidung | getrennter Hostname/Listener, strengere Limits; Plattform-Operator nur über VPN |
| GAP-INF-16 | Zeitsynchronisation und Patch-Fristen fehlen | §08 | OPS-INF-12 und Fristen aus Abschnitt 12 aufnehmen |
| GAP-INF-17 | Die Audit-Allowlist enthält keine Verbindungsdaten wie die Client-IP und verbietet Header; für die Abwehr und Aufklärung von Auth-Angriffen und für Rate-Limits am Ingress sind sie aber nötig. Zulässigkeit, Speicherort und Aufbewahrung sind nicht geregelt | §04 Audit und Fehler, §04 Auth-Angriff, §08 Baseline (Rate-Limit) | festlegen: Client-IP nur flüchtig für Rate-Limits oder zusätzlich in einem getrennten Sicherheitslog mit kurzer Aufbewahrung; Abstimmung mit Privacy- und Security-Track |
| GAP-INF-18 | «Keine öffentlich erreichbare Datenbank» ist nicht definiert für verwaltete Datenbankdienste, die nur über einen Internet-Endpunkt mit IP-Filter und TLS erreichbar sind | §08 Baseline, §08 Varianten | Begriff präzisieren (kein Endpunkt mit öffentlicher Adresse oder ausdrücklich zugelassene Ausnahme mit IP-Filter, TLS mit Zertifikatsprüfung und Alarm); Entscheid in ADR-004/E-04 |

## 18. Quellen

Abrufdatum aller Quellen: 14.12.2026. Anbieterseiten sind Selbstauskünfte.

| Nr. | Quelle |
|---|---|
| Q1 | Exoscale, GPU-Instanzen: https://www.exoscale.com/gpu/ |
| Q2 | Exoscale, Rechenzentren und Zonen: https://www.exoscale.com/datacenters/ |
| Q3 | Exoscale, Managed PostgreSQL: https://www.exoscale.com/dbaas/postgresql/ |
| Q4 | Exoscale, Compliance: https://www.exoscale.com/compliance/ |
| Q5 | Exoscale, Dokumentation DBaaS (Übersicht mit Angaben zu Partner, Endpunkten und IP-Filter) und Dedicated Hypervisors: https://community.exoscale.com/product/dbaas/ , https://community.exoscale.com/product/dbaas/overview/ und https://community.exoscale.com/product/compute/dedicated-hypervisors/ |
| Q6 | Exoscale, Dokumentation Security Groups: https://community.exoscale.com/product/networking/security-group/ |
| Q7 | Exoscale, Changelog Key Management Service: https://changelog.exoscale.com/key-management-service-available/ |
| Q8 | Infomaniak, GPU Cloud: https://www.infomaniak.com/en/hosting/gpu |
| Q9 | Infomaniak, Public Cloud; Hinweis zur regionalen GPU-Verfügbarkeit auf der zugehörigen Tarifseite: https://www.infomaniak.com/en/hosting/public-cloud und https://www.infomaniak.com/en/hosting/public-cloud/prices |
| Q10 | Infomaniak, Database Service: https://www.infomaniak.com/en/hosting/public-cloud/database |
| Q11 | Infomaniak, Zertifizierungen: https://www.infomaniak.com/en/certifications |
| Q12 | Infomaniak, Housing: https://www.infomaniak.com/en/hosting/datacenter-housing |
| Q13 | Infomaniak, Rechenzentren: https://www.infomaniak.com/en/infrastructures/datacenters |
| Q14 | cloudscale.ch, GPU-Server: https://www.cloudscale.ch/en/gpu |
| Q15 | cloudscale.ch, Rechenzentren: https://www.cloudscale.ch/en/datacenter |
| Q16 | cloudscale.ch, Sicherheit und Zertifizierung: https://www.cloudscale.ch/en/security |
| Q17 | cloudscale.ch, Marketplace: https://www.cloudscale.ch/en/marketplace |
| Q18 | cloudscale.ch, API-Dokumentation: https://www.cloudscale.ch/en/api/v1 |
| Q19 | Nine, Produkte und GPU-Server: https://www.nine.ch/en/products/ und https://www.nine.ch/en/products/gpu-server/ |
| Q20 | Green, Colocation und Standorte: https://www.green.ch/en/enterprise/data-center/colocation-housing und https://www.green.ch/en/enterprise/data-center-locations |
| Q21 | AWS, Ankündigung EC2 G6 in weiteren Regionen inkl. Zürich: https://aws.amazon.com/about-aws/whats-new/2024/10/amazon-ec2-g6-instances-additional-regions |
| Q22 | Google Cloud, GPU-Regionen und -Zonen: https://docs.cloud.google.com/compute/docs/gpus/gpu-regions-zones |
| Q23 | OpenTofu, FAQ und State-Verschlüsselung: https://opentofu.org/faq/ und https://opentofu.org/docs/language/state/encryption/ |
| Q24 | PyPI, ansible-core: https://pypi.org/project/ansible-core/ |
| Q25 | PostgreSQL, Versionspolitik: https://www.postgresql.org/support/versioning/ |
| Q26 | pgBackRest, Projektseite und News: https://pgbackrest.org/ und https://pgbackrest.org/news.html |
| Q27 | Valkey, Projektseite (BSD-Lizenz, Linux Foundation; aktuelle Version 9.2.2 vom 09.12.2026): https://valkey.io/ |
| Q28 | OpenBao, Projektseite: https://openbao.org/ |
| Q29 | Docker, Compose-Dateireferenz Netzwerke (`internal`): https://docs.docker.com/reference/compose-file/networks/ |
| Q30 | Docker, Paketfilter und `DOCKER-USER` (iptables) sowie nftables-Backend: https://docs.docker.com/engine/network/firewall-iptables/ und https://docs.docker.com/engine/network/firewall-nftables/ |
| Q31 | Docker, Ressourcenlimits und Swap: https://docs.docker.com/engine/containers/resource_constraints/ |
| Q32 | Podman, Quadlet/systemd-Units: https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html |
| Q33 | GitHub, Environments und Schutzregeln: https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments |
| Q34 | GitHub, Artifact Attestations und Offline-Prüfung: https://docs.github.com/en/actions/concepts/security/artifact-attestations und https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/verify-attestations-offline |
| Q35 | GitHub, Secure-use-Referenz für Actions: https://docs.github.com/en/actions/reference/security/secure-use |
| Q36 | Sigstore, Container signieren mit Cosign: https://docs.sigstore.dev/cosign/signing/signing_with_containers/ |
| Q37 | nginx, Kernmodul (`client_body_buffer_size`): https://nginx.org/en/docs/http/ngx_http_core_module.html |
| Q38 | systemd, coredump.conf: https://www.freedesktop.org/software/systemd/man/latest/coredump.conf.html |
| Q39 | Docker Engine, Release Notes 26.0 (CVE-2024-29018, DNS auf internen Netzen): https://docs.docker.com/engine/release-notes/26.0/ |
| Q40 | Microsoft Learn, Liste der Azure-Regionen: https://learn.microsoft.com/en-us/azure/reliability/regions-list |

Nicht geprüft werden konnten u. a. Release-Seiten auf github.com (vom Arbeitsumfeld aus nicht erreichbar) sowie die regionale GPU-Verfügbarkeit bei Microsoft Azure; entsprechende Angaben sind im Text als UNVERIFIZIERT gekennzeichnet oder weggelassen.

## 19. Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheidung | Optionen | Empfehlung |
|---|---|---|---|
| E-01 | Hosting-Anbieter Variante A (ADR-004) | (a) Schweizer IaaS mit GPU-Instanzen, Datenbank gemäss E-04; (b) dedizierte GPU-Server; (c) Colocation; (d) Hyperscaler-Region Zürich | (a); Kurzliste aus zwei Anbietern, technischer Nachweis in INFRA-02, Kosten gemäss internem Dokument, Vertragsprüfung in LEG-01 |
| E-02 | Plattform MVP (neuer ADR) | P1 Docker Compose; P2 Podman/Quadlet; P3 Kubernetes | P1; P2 als On-Prem-Option prüfen; P3 erst bei gemessenem Bedarf |
| E-03 | Egress-Architektur (neuer ADR) | (a) nur Egress-Proxy; (b) Egress-Proxy plus Router als eigener Prozess | (b) |
| E-04 | Datenbankbetrieb Variante A | verwalteter Dienst oder selbst betrieben | verwalteter Dienst nur, sofern die Prüfpunkte aus Abschnitt 7 erfüllt sind (insbesondere kein öffentlich erreichbarer Endpunkt oder freigegebene Abweichung gemäss GAP-INF-18, akzeptierter Unterauftragnehmer hinter dem Dienst, Backup-Aufbewahrung passend zu §05); sonst selbst betrieben. Nach heutigem Stand der Anbieterangaben ist der Selbstbetrieb als gleichwertige Option einzuplanen |
| E-05 | Privates Betriebs-Repo und Sichtbarkeit der Release-Images | (a) alles im öffentlichen Repo; (b) Trennung öffentlich/privat | (b); über Sichtbarkeit der Images entscheidet der Auftraggeber zusammen mit der Lizenzfrage |
| E-06 | Supportzeiten und Messung der Verfügbarkeit | (a) Bürozeiten mit Bereitschaft nach bestem Bemühen; (b) 24/7-Bereitschaft | (a) für den Pilot, vertraglich klar benannt; Ziel 99.5 % als Messgrösse, nicht als Zusage. Folge von (a): RTO ≤ 4 h gilt nur innerhalb der Supportzeiten, und ein Ausfall ausserhalb davon kann das Monatsziel allein verfehlen lassen |
| E-07 | Unabhängiges Review bei sehr kleinem Team | (a) gegenseitig im Team; (b) zusätzlich externe Security-Fachperson für sicherheitsrelevante Pfade | (b) |
| E-08 | Externer Dienst für Alarmzustellung und Verfügbarkeitsmessung | (a) selbst betrieben; (b) externer Dienst als Unterauftragnehmer (nur Metadaten) | (b), sofern in der Subprozessor-Liste geführt |
| E-09 | Secret Store (ADR-007) | K1–K4 gemäss Abschnitt 9.2 | K1 für Variante A, K3 für Variante B |
| E-10 | Betriebsmodell Variante B (ADR-008) | (a) Kunde betreibt Host, LeLu liefert Bundle; (b) LeLu betreibt im Kundennetz | (a) für den MVP, mit enger Kompatibilitätsmatrix |
| E-11 | Redundanz der Inferenz | (a) ein Host mit dokumentiertem Ersatzverfahren; (b) zwei Hosts | (a) für den Pilot, Entscheid nach Lastmessung (Track «scale») |

## 20. Auswirkungen auf das Backlog

Alle Tickets konkretisieren das Spec-Ticket OPS-01 (§11) bzw. liefern Vorleistungen für SEC-01. Grössen: S ≤ 2 Tage, M ≤ 5 Tage, L > 5 Tage (Schätzung, nach Discovery zu bestätigen).

| Ticket | Inhalt | Abhängigkeit | Done | Grösse | Phase |
|---|---|---|---|---|---|
| INFRA-01 | Spike: Compose-Topologie mit Zonen, Baseline, Egress-Proxy, GPU-Container; Vergleich Docker/Podman; DNS-Canary | ARCH-01 | Nachweise aus Abschnitt 5.4 lokal reproduzierbar, Bericht | M | S0/S1 |
| INFRA-02 | Technischer Nachweis bei zwei Hosting-Kandidaten (GPU-Freischaltung, private Netze, Datenbankdienst, KMS, Objektspeicher) | E-01 | Prüfbericht als Grundlage für ADR-004 | M | S0 |
| INFRA-03 | Lokaler Stack: Compose mit Fake Provider, Test-OIDC, synthetischen Fixtures | INFRA-01, API-01 | `docker compose up` startet reproduzierbar ohne Internetpfad | M | S1 |
| INFRA-04 | CI-Pipeline S1–S5 inkl. Policy-Check für Compose/IaC und Branch-Schutz | SEC-01 | Pflicht-Checks aktiv, Fork-PR ohne Secrets nachgewiesen | M | S1 |
| INFRA-05 | Build, SBOM, Signatur, Provenance (S6) und Verifikation im Deploy-Dienst | INFRA-04 | Deploy verweigert unsignierte oder ungepinnte Images | M | S1/S5 |
| INFRA-06 | IaC-Module (OpenTofu) und Host-Rollen (Ansible) für Staging | INFRA-02 | Staging aus leerem Konto reproduzierbar aufgebaut | L | S5 |
| INFRA-07 | Host-Härtung «keine Rohtexte» inkl. Reverse-Proxy-Konfiguration und Prüf-Metriken | INFRA-06 | T08/T19-Canaries grün, Swap-/Core-Dump-Alarm getestet | M | S5 |
| INFRA-08 | Secret-Management gemäss ADR-007 inkl. Rotationsübung | ROUTE-01 | Rotation je Secret-Klasse protokolliert (T12) | M | S3/S5 |
| INFRA-09 | Backup, PITR, Lösch-/Widerrufsjournal, Schlüsselhinterlegung, nächtlicher Restore-Test des Verfahrens, Prüfung der echten Backups in der Produktionszone | DB-01, AUD-01 | Restore-Protokoll mit gemessener Dauer, Abgleich nachgewiesen (T12), Wiederherstellung mit hinterlegtem Schlüssel geübt | L | S5 |
| INFRA-10 | Observability: Metrikkatalog, Log-Allowlist, Alarme inkl. Totmann-Alarm, externe Verfügbarkeitsmessung | AUD-01 | Alarme aus §08 ausgelöst und zugestellt; Ausfall der Überwachung wird gemeldet; Canary in Metriken/Logs negativ | M | S5 |
| INFRA-11 | Deploy-Dienst (Pull-Modell), Staging-Automatik, Production-Freigabe, Rollback | INFRA-05, INFRA-06 | geübter Rollback, Freigabeprotokoll | L | S5 |
| INFRA-12 | Runbooks RB-01 bis RB-14 mit Übung der sieben Pflicht-Runbooks | INFRA-06 | Runbooks im Repo, Übungsprotokolle | L | S5 |
| INFRA-13 | On-Prem-Bundle, Offline-Installation/-Upgrade, Workflow mit T15 | INFRA-05, PRIV-01 | RG-11 und RG-12 erfüllt | L | S5/R1.1 |
| INFRA-14 | Production-Umgebung und Release-Gate-Evidenz | INFRA-06 bis INFRA-12, QA-01 | Checkliste Abschnitt 14 vollständig | M | S6–7 |

Kapazitätshinweis: Sechs Tickets liegen ganz in S5 (INFRA-06, -07, -09, -10, -11, -12), drei weitere teilweise (INFRA-05, -08, -13). Von den sechs haben vier die Grösse L (je mehr als 5 Tage) und zwei die Grösse M (je mehr als 2 und bis 5 Tage). Das ergibt mindestens rund 30 Personentage, also mehr, als ein Zwei-Wochen-Sprint mit zwei Entwicklern (20 Personentage, §11) neben der übrigen Arbeit hergibt. Die Zuordnung aus §11 (S5: «Staging/IaC, Backup/Restore, Observability, Dokumentation») ist so nicht haltbar. Empfehlung: INFRA-06 und INFRA-11 nach dem Hosting-Entscheid bereits ab S2 beginnen, INFRA-12 laufend mit den jeweiligen Tickets erarbeiten; andernfalls verschiebt sich der Release Candidate. Die Schätzung ist nach Discovery zu bestätigen.

Rückwirkungen auf bestehende Tickets: DB-01 (Versionsfeld für Pepper, Rolle für Backup, Journal für Löschungen und Widerrufe, gegebenenfalls nur lesende Router-Rolle gemäss Abschnitt 9.2), AUD-01 (Speicherort und Retention des Audit-Exports), ROUTE-01 (Router als eigener Prozess, Secret-Port), PRIV-01 (Runtime-Anforderungen: kein Egress, keine Logs, read-only), QA-01 (GPU-Testläufe ausserhalb der PR-Pipeline).
