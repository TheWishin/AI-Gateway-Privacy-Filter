# Compose-Aufbau für Entwicklung und Pilot

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §02 (Architekturentscheidung, Request Lifecycle Schritt 8), §03 Fail closed, §04 (SSRF, Secret Exposure, Supply Chain), §08 (Environments, Local AI Deployment, Baseline), §12 Repo-Struktur `infra/`; `docs/infrastructure/infrastrukturplanung.md` Abschnitte 3.1, 3.4, 4, 5; `docs/design/platform/ops/bereitstellungsvarianten.md` (R-03, R-05, 7.1)

## 1. Zweck und Abgrenzung

Dieses Dokument legt den Compose-Aufbau der Laufzeitumgebung fest: Dienste, Netze, Volumes, Profile und Ressourcengrenzen für die lokale Entwicklung (inklusive CI) und für den Pilot auf einer einzelnen Maschine. Die vollständige, kommentierte Referenzdatei liegt daneben: [`compose.reference.yaml`](compose.reference.yaml). Sie ersetzt den Auszug aus Abschnitt 5.2 der Infrastrukturplanung und ist mit ihm konsistent (Zonen Z1–Z6, Flüsse F01–F09).

**Kein produktiver Betrieb ohne Freigabe.** Die Datei ist ein Entwurf, kein Produktcode. Sie wurde weder gestartet noch mit einem Compose-Parser geprüft. Pentest und rechtliche Prüfung sind offen und nicht ersetzbar.

Nicht Teil dieses Dokuments (eigene Arbeitspakete unter `docs/design/platform/ops/`): Start- und Abschaltreihenfolge im Detail, Härtung der Abbilder, Egress-Allowlists, Geheimnisverwaltung, TLS-Zertifikate, Kapazitätsmessung.

**Abgrenzung zum Demo-Schnitt D1:** D1 (Charter §13) läuft als ein Prozess mit SQLite. Der hier beschriebene Aufbau ist das Zielbild für MVP und Pilot. Er gilt nicht für D1.

## 2. Diensttabelle

Ressourcenwerte sind **Annahmen** bis zur Messung im Arbeitspaket Kapazität (Track «scale»). `memswap_limit` ist bei allen Diensten gleich `mem_limit` (kein Swap im Container, Infrastrukturplanung `[Q31]`).

| Dienst | Zweck | Netz(e) | veröffentlichte Ports | Volumes | CPU / RAM | Profil |
|---|---|---|---|---|---|---|
| `ingress` | Eingang: TLS-Terminierung (1.2+, bevorzugt 1.3), Body-Limit 64 KiB, Rate-Limit, keine Body-Logs; leitet `/` an `web`, `/v1/` und `/api/` an `gateway` | `public`, `edge` | dev: `127.0.0.1:8443→8443`; pilot: `443→8443` | keine (Konfiguration als `configs`, Schlüssel als `secrets`) | 0.5 / 256 MiB | dev, pilot |
| `web` | ausgelieferte statische Weboberfläche (SPA), keine Serverlogik | `edge` | keine | keine | 0.25 / 128 MiB | dev, pilot |
| `gateway` | Data Plane, Control Plane, BFF, Privacy Engine; hält Rohtext nur im RAM | `edge`, `detect`, `data`, `route`, `egress_idp` | keine | keine | 2.0 / 1 GiB | dev, pilot |
| `router` | Provider Router (gleiches Abbild, eigener Prozess); sieht nur die transformierte Allowlist-Payload | `route`, `egress_rt` | keine | keine | 1.0 / 512 MiB | dev, pilot |
| `postgres` | PostgreSQL mit RLS: Metadaten, Policies, Audit | `data` | keine | `pg_data` (einziges persistentes Volume) | 1.0 / 1 GiB | dev, pilot |
| `valkey` | Zählerdienst für Rate-Limits und Quoten, ohne Persistenz, keine Promptdaten | `data` | keine | keine | 0.25 / 128 MiB | dev, pilot |
| `classifier` | lokaler Klassifizierer auf GPU; nur Klassifikation, kein Egress | `detect` | keine | `${MODEL_DIR}:/models:ro` | 4.0 / 12 GiB Host-RAM + 1 GPU | pilot |
| `egress-proxy` | einziger Dienst mit Aussenroute; nur `CONNECT` auf gelistete FQDN:443; getrennte Listener je Quellnetz | `egress_rt`, `egress_idp`, `egress_ext` | keine | keine | 0.5 / 128 MiB | pilot |
| `classifier-dev` | lokaler Klassifizierer auf CPU, Alias `classifier` | `detect` | keine | `${MODEL_DIR}:/models:ro` | 4.0 / 8 GiB | dev |
| `egress-proxy-dev` | gleicher Proxy, Alias `egress-proxy`; einziges Aussennetz ist das interne `provider_sim` | `egress_rt`, `egress_idp`, `provider_sim` | keine | keine | 0.5 / 128 MiB | dev |
| `fake-provider` | deterministischer simulierter Anbieter, nur synthetische Daten | `provider_sim` | keine | keine | 0.25 / 128 MiB | dev |

Summe der Limits im Pilotprofil: 9.5 CPU, rund 15.1 GiB Host-RAM, 1 GPU. **Annahme:** Pilotmaschine mit mindestens 12 vCPU, 32 GiB RAM und einer GPU, deren Speicher für das gewählte Klassifikationsmodell reicht (Wahl nach ADR-003). `mem_limit` begrenzt den GPU-Speicher nicht (Infrastrukturplanung 5.1, **UNVERIFIZIERT (Modellwissen)**); das Budget wird in der Runtime fest konfiguriert.

## 3. Netzaufteilung

| Netz | `internal` | Mitglieder | Zweck / Fluss | Profil |
|---|---|---|---|---|
| `public` | nein | `ingress` | F01: einziger veröffentlichter Port; Host-Firewall sperrt neue ausgehende Verbindungen | dev, pilot |
| `edge` | ja | `ingress`, `gateway`, `web` | F02 | dev, pilot |
| `detect` | ja | `gateway`, `classifier` bzw. `classifier-dev` | F03; Rohtext nur im RAM | dev, pilot |
| `data` | ja | `gateway`, `postgres`, `valkey` | F04, F05 | dev, pilot |
| `route` | ja | `gateway`, `router` | F06; nur transformierte Payload | dev, pilot |
| `egress_rt` | ja | `router`, Egress-Proxy (Listener 3128) | F07, F10 (Anbieter, KMS) | dev, pilot |
| `egress_idp` | ja | `gateway`, Egress-Proxy (Listener 3129) | F09 (nur IdP-Hosts) | dev, pilot |
| `egress_ext` | nein | `egress-proxy` | Aussenroute, Host-Firewall erlaubt nur 443/tcp | pilot |
| `provider_sim` | ja | `egress-proxy-dev`, `fake-provider` | Ersatz für `egress_ext`; kein Internetpfad | dev |

```mermaid
flowchart LR
  CL["Client"] -->|"public: 443 bzw. 127.0.0.1:8443"| IN["ingress"]
  IN -->|edge| WEB["web"]
  IN -->|edge| GW["gateway"]
  GW -->|detect| CLS["classifier"]
  GW -->|data| PG[("postgres")]
  GW -->|data| VK[("valkey")]
  GW -->|route| RT["router"]
  RT -->|"egress_rt :3128"| EP["Egress-Proxy"]
  GW -->|"egress_idp :3129"| EP
  EP -->|"pilot: egress_ext"| EXT["freigegebene Anbieter, KMS, IdP"]
  EP -.->|"dev: provider_sim"| FP["fake-provider"]
```

Regeln der Netzaufteilung:

1. **N-01** Nur `ingress` veröffentlicht einen Port. Kein anderer Dienst erhält `ports:`, auch nicht im Entwicklungsprofil; Diagnose über `docker compose exec`.
2. **N-02** `postgres`, `valkey` und der Klassifizierer hängen ausschliesslich an internen Netzen ohne Aussenzugang (`internal: true`, Infrastrukturplanung `[Q29]`).
3. **N-03** Ausgehend spricht nur der Router-Pfad zu Anbietern: `router` → `egress_rt` → Egress-Proxy. Das `gateway` erreicht den Proxy nur über `egress_idp`, dessen Listener ausschliesslich IdP-Hosts zulässt. Das `gateway` hat kein Netz mit dem Anbieter-Listener (§08 Baseline «separate Egress-Policy nur für Router»).
4. **N-04** `router` teilt kein Netz mit `classifier`, `postgres` oder `valkey`; `classifier` teilt kein Netz mit `router` (Flussmatrix 3.4, verbotene Flüsse).
5. **N-05** Kein Container verwendet `network_mode: host`; Namensauflösung nach aussen hat nur der Egress-Proxy (Infrastrukturplanung 5.3 Punkt 5).

## 4. Volumes, Konfiguration und Geheimnisse

| Art | Name | Inhalt | Regel |
|---|---|---|---|
| Volume | `pg_data` | Datenbankdateien (Metadaten, nie Rohtext) | einzige persistente Schreibstelle; Sicherung gemäss Infrastrukturplanung 10 |
| Bind, `:ro` | `${MODEL_DIR}` | Modellartefakte mit dokumentiertem Digest | kein Schreibpfad im Klassifizierer; Digest-Prüfung beim Start (`START_MODEL_DIGEST`) |
| tmpfs | `/tmp` je Dienst | flüchtige Arbeitsdateien | `noexec,nosuid,nodev`, 16 bis 64 MiB |
| `configs` | `ingress_conf`, `router_routes` | je Umgebung eine Datei (`*.dev.*`, `*.pilot.*`) über `${GATEWAY_ENV}` | keine Geheimnisse; Router-Routen ohne Ausweichliste |
| `configs` | `egress_allowlist_pilot`, `egress_allowlist_dev` | Allowlist je Profil | dev: nur `fake-provider.internal.test`; pilot: nur freigegebene Hosts, kein Fake-Host, keine Wildcards |
| `secrets` | 14 Einträge, z. B. `tls_key`, `db_app_password`, `api_key_pepper`, `provider_kek_ref` | Dateien unter `${GATEWAY_SECRETS_DIR}` (tmpfs des Hosts) | keine Werte im Repository; dev mit offensichtlich unechten, lokal erzeugten Werten |

## 5. Profile: Entwicklung und Pilot

Jeder Dienst trägt mindestens ein Profil. `docker compose up` ohne Profil startet nichts.

| Merkmal | `dev` (lokal und CI) | `pilot` (eine Maschine) |
|---|---|---|
| Aufruf | `COMPOSE_PROFILES=dev GATEWAY_ENV=dev docker compose up` | `COMPOSE_PROFILES=pilot GATEWAY_ENV=pilot docker compose up` |
| Eingang | nur `127.0.0.1:8443`, Zertifikat einer lokalen Entwicklungs-CA | `443`, Zertifikat gemäss Arbeitspaket TLS; Zertifikatsbezug auf Host-Ebene (E3), nie im Container |
| Klassifizierer | `classifier-dev` auf CPU | `classifier` mit GPU-Reservierung |
| Anbieter | ausschliesslich `fake-provider` über `egress-proxy-dev` | freigegebene Anbieter über `egress-proxy`; kein Fake Provider |
| Internetpfad | keiner (`provider_sim` ist intern) | nur `egress-proxy` über `egress_ext`, 443/tcp |
| Geheimnisse | unechte Werte, lokal erzeugt | echte Werte, zur Laufzeit in tmpfs bereitgestellt |
| Daten | synthetische Fixtures | Metadaten; im Pilot nur synthetische oder freigegebene Daten (Charter §3) |
| IdP | nicht enthalten (D1 nutzt lokalen Demo-Administrator) | über `egress_idp`, Host aus ADR-002 |

Regeln:

1. **P-01** `dev` und `pilot` sind gegenseitig ausgeschlossen. Der `gateway` erhält `COMPOSE_PROFILES` als `ACTIVE_PROFILES` und verweigert den Start (Prüfcode `START_PROFILE_EXCLUSIVE`, Vorschlag), wenn beide Profile aktiv sind oder wenn `GATEWAY_ENV` nicht zum Profil passt.
2. **P-02** Der Fake Provider existiert nur im Profil `dev`. Im Pilotprofil starten weder `fake-provider` noch `egress-proxy-dev`, und kein laufender Dienst hängt am Netz `provider_sim`; die Pilot-Allowlist enthält keinen Fake-Host. Zusätzlich gilt `START_FAKE_PROVIDER` aus `bereitstellungsvarianten.md` 7.1.
3. **P-03** Keine automatische Ausweichroute: Die Routendatei ordnet jedem Modell genau eine Route zu und kennt kein Feld für Ausweichrouten. Ist Anbieter, Proxy oder Klassifizierer nicht erreichbar, lehnt das Gateway ab (§03 Fail closed, §08 Local AI Deployment).
4. **P-04** Es gibt keinen Schalter für fail-open. Volle Warteschlange des Klassifizierers (`CLASSIFIER_MAX_QUEUE`) führt zur Ablehnung, nie zu einer anderen Route.
5. **P-05** Der `gateway` hat kein `depends_on` auf Klassifizierer oder Proxy, weil diese je Profil anders heissen. Er meldet sich erst bereit, wenn Klassifizierer, Router, Datenbank und Zählerdienst erreichbar sind; vorher liefert der Eingang einen Fehler und leitet keine Anfrage weiter.
6. **P-06** Gleiche Abbilder mit gleichen Digests in beiden Profilen (R-05). Unterschiede nur in Profil, Konfiguration und Geheimnissen.

## 6. Härtung in der Referenzdatei

Alle Dienste übernehmen den Anker `x-hardened` (direkt oder über `x-classifier` und `x-egress-proxy`).

| Kontrolle (§08 Baseline) | Umsetzung |
|---|---|
| non-root | `user: "10001:10001"`; projekteigene Abbilder mit festem Benutzer; Eingang lauscht auf 8443 |
| read-only Root-Dateisystem | `read_only: true`; beschreibbar nur tmpfs und bei `postgres` das Volume `pg_data` |
| Capabilities | `cap_drop: [ALL]`, `no-new-privileges:true`, kein `privileged` |
| Ressourcengrenzen | `cpus`, `mem_limit`, `memswap_limit`, `pids_limit: 256` bei jedem Dienst |
| Abbilder | nur `@sha256:${DIGEST_*:?}`; fehlt die Variable, bricht Compose die Interpolation ab, es gibt keinen Tag als Rückfall |
| Docker-Socket | kein Mount, kein `network_mode: host`, keine Host-Namespaces |
| Core-Dumps | `ulimits: { core: 0 }` |
| Geheimnisse | nur Compose-`secrets` aus Dateien; keine Umgebungsvariable mit Geheimnis |
| Logs | Treiber `local` mit Grössenbegrenzung; Inhalt nur Metadaten (Infrastrukturplanung 12) |

Verhalten von `${VAR:?}`, `profiles`, `configs`, `init`, `deploy.resources.reservations.devices` und `POSTGRES_PASSWORD_FILE`: **UNVERIFIZIERT (Modellwissen)**, im Spike INFRA-01 gegen die Compose-Dokumentation und die eingesetzte Version zu prüfen.

## 7. Strukturabgleich ohne Parser

Eine YAML-Syntaxprüfung mit der Python-Standardbibliothek ist nicht möglich (kein YAML-Modul). Es wurde kein Container gestartet und nichts installiert. Stattdessen wurde die Struktur am 15.12.2026 mit `awk`/`grep` gelesen und manuell gegen die Diensttabelle abgeglichen.

| Prüfpunkt | Befehl (Arbeitsverzeichnis `docs/design/platform/ops`) | Ergebnis | Erwartung erfüllt |
|---|---|---|---|
| Dienste | `awk` über Block `services:` | `ingress web gateway router postgres valkey classifier egress-proxy classifier-dev egress-proxy-dev fake-provider` (11) | ja, entspricht Abschnitt 2 |
| Veröffentlichte Ports | `grep -n "ports:"` | genau eine Zeile (85, `ingress`) | ja, N-01 |
| Digest-Pflicht | `grep -n "image:" \| grep -vc "@sha256:"` | 0 von 9 `image:`-Zeilen ohne Digest (7 Dienste, 2 Anker) | ja |
| Verbotene Schlüssel | `grep -nE "docker\.sock\|privileged\|network_mode\|pid:\|ipc:\|:latest"` | 2 Treffer, beide in Kommentarzeilen (18, 39) | ja |
| Härtung | `grep -c "<<: \*hardened"` und Anker-Merges | 9 direkte + 4 über Anker = 13 Merges für 11 Dienste und 2 Anker | ja |
| Ressourcengrenzen | `grep -c "mem_limit"`, `grep -n "cpus:"` | 10 Definitionen; Egress-Anker deckt 2 Dienste ab → alle 11 Dienste begrenzt | ja |
| Root-Benutzer | `grep -c 'user: "0\|user: root'` | 0 | ja |
| Nicht interne Netze | `awk` über Block `networks:` | nur `public` und `egress_ext` | ja, N-02 |
| Profile | `grep -n "profiles:"` | 6× `[dev, pilot]`, 2× `[pilot]`, 3× `[dev]` | ja, Abschnitt 5 |
| Fake Provider | `grep -n "fake"` | Dienst, Netz `provider_sim` und TLS-Geheimnisse nur im Profil `dev`; Pilot-Allowlist-Kommentar schliesst ihn aus | ja, P-02 |

Manueller Abgleich der Netzmitgliedschaften je Dienst gegen Abschnitt 3: übereinstimmend. Nicht geprüft und nur durch einen Compose-Parser oder Start prüfbar: YAML-Syntax, Auflösung der Anker, Interpolation, Verhalten der Aliase bei getrennten Profilen.

## 8. Änderungsvorschläge

| Nr. | Änderungsvorschlag | Begründung |
|---|---|---|
| ÄV-CMP-01 | Infrastrukturplanung Abschnitt 4 «Deployment: `docker compose up`» ersetzen durch Aufruf mit Profil | jeder Dienst ist profilgebunden; ein Start ohne Profil soll nichts starten statt einer unklaren Mischung |
| ÄV-CMP-02 | Egress-Proxy als zwei profilgebundene Dienste (`egress-proxy`, `egress-proxy-dev`) mit gleichem Alias statt eines Dienstes wie im Auszug 5.2 | Compose kann Netzmitgliedschaften nicht je Profil ändern; so bleibt der Pfad des Routers in beiden Profilen identisch (T07) und der Pilot kennt `provider_sim` nicht |
| ÄV-CMP-03 | `web` als eigener statischer Dienst hinter dem Eingang; Alternative: Auslieferung durch `gateway` wie in D1 | trennt statische Auslieferung vom Prozess mit Rohtext; Entscheid zusammen mit ADR zu H5 (Vite-SPA und BFF) |
| ÄV-CMP-04 | Klassifizierer als zwei Dienste (CPU in `dev`, GPU in `pilot`) | GPU-Reservierung lässt sich nicht je Profil schalten; Entwicklung soll ohne GPU möglich sein |

## 9. Annahmen

1. Alle Abbilder werden vom Projekt mit Benutzer 10001 und einem Prüfprogramm `/app/bin/healthcheck` gebaut (Arbeitspaket gehärtete Abbilder).
2. Klassifizierer-Runtime nach ADR-003 lässt sich mit read-only Root, Modell-Volume `:ro` und ohne persistenten Cache betreiben; die Umgebungsvariablen `CLASSIFIER_*` sind Platzhalter eines eigenen Startskripts.
3. PostgreSQL läuft mit Benutzer 10001, read-only Root und tmpfs für den Socket-Pfad; TLS auch im internen Netz (Infrastrukturplanung F04).
4. Valkey akzeptiert ACL-Datei als Compose-Secret; ohne Persistenz (`--save ""`, `--appendonly no`).
5. Compose verlangt Secret-Dateien nur für aktive Dienste. Trifft das nicht zu, wandern die Fake-Provider-Geheimnisse in eine Zusatzdatei für `dev`.
6. Ressourcenwerte sind Startwerte ohne Messung.

## Offene Punkte

| Nr. | Offener Punkt | Abhängigkeit |
|---|---|---|
| OP-CMP-01 | Referenzdatei mit Compose-Parser und im Spike prüfen (Syntax, Aliase, Profile, Interpolation, DNS-Canary, Nachweise aus Infrastrukturplanung 5.4) | INFRA-01, INFRA-03 |
| OP-CMP-02 | Ressourcengrenzen und Pilotmaschine nach Messung festlegen; GPU-Speicherbudget des Klassifizierers | Arbeitspaket Kapazität, ADR-003 |
| OP-CMP-03 | Durchsetzung von P-01 (gegenseitiger Ausschluss der Profile) über Startprüfung oder Startskript entscheiden | Arbeitspaket Start- und Abschaltverhalten |
| OP-CMP-04 | Datenbankmigration als einmaliger Dienst und Rollenmodell der DB (App, Migration, Backup, Router-Lesen F14) ergänzen | DB-01, ADR-005, E-03 |
| OP-CMP-05 | Test-IdP für `dev` sowie Weg des Browsers zum IdP im Pilot klären; lokaler Generationsserver (F08) und Profil `external-route` für On-Premises in eine Erweiterung aufnehmen | ADR-002, ADR-008, `bereitstellungsvarianten.md` R-03 |

Auswirkungen auf das Backlog: INFRA-01 und INFRA-03 übernehmen OP-CMP-01; INFRA-04 ergänzt die statischen Prüfungen aus Abschnitt 7 als CI-Gate.
