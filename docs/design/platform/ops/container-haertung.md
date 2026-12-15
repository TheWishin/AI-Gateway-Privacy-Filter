# Gehärtete Container-Abbilder

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §02 (Request Lifecycle Schritt 8, Trust Boundaries), §04 (Supply Chain, Secret Exposure), §08 (Baseline, Local AI Deployment, CI/CD, Release Gate), §10 (T08, T15, T19); `docs/infrastructure/infrastrukturplanung.md` Abschnitte 5.1, 8.1, 12, 14; `docs/design/platform/ops/compose-aufbau.md` Abschnitt 6 und Annahmen 1–3

## 1. Zweck und Abgrenzung

Dieses Dokument legt die Härtungsvorgaben für die vom Projekt gebauten Container-Abbilder fest: Basis, Benutzer, beschreibbare Pfade, Laufzeitoptionen und Bauregeln. Daraus folgt eine prüfbare Checkliste (Abschnitt 8), die als Merge- und Release-Kriterium dient.

**Kein produktiver Betrieb ohne Freigabe.** Alle Werte sind Entwurf. Es wurde kein Abbild gebaut und kein Container gestartet. Pentest und rechtliche Prüfung sind offen und nicht ersetzbar.

Geltungsbereich:

| Abbild | Compose-Dienst(e) | Inhalt |
|---|---|---|
| `gateway` | `gateway`, `router` (gleiches Abbild, anderer Einstiegspunkt) | FastAPI-Anwendung, Privacy Engine, Provider Router |
| `ingress` | `ingress` | Reverse Proxy: TLS, Body-Limit 64 KiB, Rate-Limit |
| `web` | `web` | statisch ausgelieferte Weboberfläche (SPA) |
| `classifier` | `classifier` (GPU), `classifier-dev` (CPU) | lokale Klassifizierer-Laufzeit, Modell read-only eingebunden |
| `migrate` | `migrate` (einmaliger Auftrag, neu) | Alembic-Migrationen mit eigener DB-Rolle |

Nicht im Detail behandelt: `egress-proxy`, `postgres`, `valkey`, `fake-provider`. Sie übernehmen die Baseline aus Abschnitt 3 unverändert; die Ausnahme `pg_data` ist in `compose-aufbau.md` Abschnitt 6 beschrieben. Netzwerk-Allowlists, Geheimnisverwaltung und TLS haben eigene Arbeitspakete.

**Demo-Schnitt D1 (Charter §13):** D1 läuft als ein Prozess, der API und gebaute Oberfläche ausliefert. Für D1 gilt die Zeile `gateway` aus Abschnitt 4 sinngemäss; der Mindestumfang ist in Abschnitt 8 in der Spalte «D1» markiert.

## 2. Kennzeichnungen

- **Annahme** = begründeter Vorschlag ohne Spezifikationsvorgabe. **Änderungsvorschlag** = Abweichung oder Ergänzung zu Spezifikation oder bestehendem Konzept, mit Begründung (Abschnitt 9).
- **UNVERIFIZIERT (Modellwissen)** = Verhalten von Drittprodukten, nicht gegen eine Quelle geprüft. `[Qnn]` verweist auf die Quellenliste der Infrastrukturplanung (Abschnitt 18, Abruf 14.12.2026).
- Alle UID/GID, Grössen und Hostnamen sind synthetische Beispielwerte (`registry.example.test`).

## 3. Baseline für alle Abbilder

Nummerierte Regeln; Abweichungen nur über Abschnitt 7 (GPU) oder einen Änderungsvorschlag.

1. **B-01 Benutzer:** fester numerischer Benutzer `10001:10001` im Abbild (`USER 10001:10001`) und in Compose (`user:`). Kein Benutzername als einzige Angabe, kein Root, kein `sudo`, keine setuid/setgid-Programme im Endabbild.
2. **B-02 Dateisystem:** `read_only: true`. Beschreibbar nur tmpfs-Pfade aus Abschnitt 4, jeweils `noexec,nosuid,nodev` und mit Grössengrenze. Anwendungscode gehört `root:root` mit Modus `0555`/`0444`; der Laufzeitbenutzer kann ihn nicht ändern.
3. **B-03 Capabilities:** `cap_drop: [ALL]`, kein `cap_add`. Alle Ports > 1024 (Eingang 8443), damit `NET_BIND_SERVICE` entfällt.
4. **B-04 Privilegien:** `security_opt: ["no-new-privileges:true"]`; Seccomp-Standardprofil der Runtime (kein `seccomp=unconfined`); AppArmor- bzw. SELinux-Standardprofil, wo der Host es bietet. Kein `privileged`, kein `network_mode: host`, kein `pid`/`ipc`/`uts: host`, kein `userns_mode: host`.
5. **B-05 Ressourcen:** `cpus`, `mem_limit`, `memswap_limit` gleich `mem_limit` (kein Swap im Container `[Q31]`), `pids_limit`, `ulimits: { core: 0, nofile: <Wert> }`. Werte aus `compose-aufbau.md` Abschnitt 2 bis zur Messung (Track «scale»).
6. **B-06 Mounts:** kein Docker- oder Containerd-Socket, keine Host-Pfade ausser Modellverzeichnis (`:ro`) und Compose-`secrets`/`configs`. Kein beschreibbares Volume ausser `pg_data`.
7. **B-07 Referenz:** Abbild ausschliesslich per Digest (`name@sha256:…`), nie per Tag; ohne Digest verweigert der Start (`${DIGEST_*:?}`).
8. **B-08 Geheimnisse:** nur als Dateien unter `/run/secrets/` zur Laufzeit; keine Geheimnisse in Umgebungsvariablen, Schichten, Labels oder Build-Argumenten.
9. **B-09 Prozess:** `init: true` (Signalweitergabe, Zombie-Abbau); Healthcheck über `/app/bin/healthcheck` ohne Shell; Abschalten mit `SIGTERM` und `stop_grace_period`.
10. **B-10 Logs:** nur Metadaten auf stdout/stderr, Treiber `local` mit Grössengrenze; keine Logdateien im Container.

## 4. Tabelle je Abbild

| Merkmal | `gateway` (inkl. `router`) | `ingress` | `web` | `classifier` | `migrate` |
|---|---|---|---|---|---|
| Basisabbild-Klasse | minimale Python-3.12-Laufzeit ohne Shell und ohne Paketmanager (distroless-Klasse) | minimaler Reverse Proxy, unprivilegierte Variante, ohne Shell wo möglich | minimaler statischer Dateiserver ohne Shell (Klasse wie `ingress`) | minimale Laufzeit mit GPU-Benutzerbibliotheken der gewählten Runtime (ADR-003); dasselbe Abbild mit gleichem Digest auch für `classifier-dev` auf CPU (`compose-aufbau.md` P-06) | wie `gateway` (gleiche Python-Basis, eigenes Bauziel) |
| Benutzer-ID | 10001:10001 | 10001:10001 | 10001:10001 | 10001:10001; zusätzlich Gruppe für GPU-Geräte nur falls Gerätedateien es verlangen (Abschnitt 7, G-05) | 10001:10001 |
| read-only Root | ja | ja | ja | ja | ja |
| tmpfs-Pfade | `/tmp` 16m | `/tmp` 32m; Proxy-Puffer- und Laufzeitpfade (z. B. `/var/cache/<proxy>`, `/run/<proxy>`) je 8m | `/tmp` 8m | `/tmp` 64m, `/home/app` 16m (Laufzeit-Caches, JIT-Cache, Schlüsseldatei der Runtime falls erzwungen), `/dev/shm` per `shm_size` | `/tmp` 16m |
| Capabilities | keine (`ALL` entfernt) | keine | keine | keine | keine |
| seccomp / no-new-privileges | Standardprofil / ja | Standardprofil / ja | Standardprofil / ja | Standardprofil / ja (keine Seccomp-Abweichung; Gerätezugriff siehe Abschnitt 7) | Standardprofil / ja |
| Ressourcenlimits (Startwerte, Annahme) | 2.0 CPU / 1 GiB, `router` 1.0 / 512 MiB; pids 256 | 0.5 / 256 MiB; pids 128 | 0.25 / 128 MiB; pids 64 | 4.0 / 12 GiB Host-RAM; pids 256; genau eine GPU per Geräte-ID; GPU-Speicherbudget in der Runtime | 0.5 / 256 MiB; pids 64; Laufzeitgrenze 10 min, durchgesetzt vom Deploy-Werkzeug (Compose bietet dafür keine eigene Option, **UNVERIFIZIERT (Modellwissen)**) |
| Netzzugang | `gateway`: `edge`, `detect`, `data`, `route`, `egress_idp`; `router`: `route`, `egress_rt`; alle intern | `public` (einziger veröffentlichter Port), `edge` | nur `edge` | nur `detect` (intern, kein Egress, kein DNS nach aussen) | nur `data` (intern) |
| Geheimnisse | Gateway: DB-App-Passwort, Pepper, Session-Schlüssel; Router: Provider-KEK-Referenz | TLS-Schlüssel | keine | keine | DB-Migrationspasswort (eigene Rolle, Master v0.2 §05) |
| Neustart | `unless-stopped` | `unless-stopped` | `unless-stopped` | `unless-stopped` | `"no"`; Exit-Code ≠ 0 stoppt das Deployment |

Hinweise zur Tabelle:

1. `gateway` kompiliert Python-Bytecode beim Bau; zur Laufzeit gilt `PYTHONDONTWRITEBYTECODE=1`. Die Anwendung schreibt keine Dateien ausser kurzlebigen Puffern in `/tmp`; Request-Bodies bleiben im RAM (Body-Limit 64 KiB).
2. `ingress` puffert Request-Bodies bis zum Body-Limit im RAM; grössere Bodies werden abgewiesen, nicht auf Platte gepuffert (Infrastrukturplanung 12, `[Q37]`). Puffer-Pfade liegen trotzdem auf tmpfs, damit eine Fehlkonfiguration nicht auf persistenten Speicher schreibt.
3. `web` enthält nur gebaute Dateien; keine Node-Laufzeit im Endabbild.
4. `migrate` ist ein eigener Compose-Dienst, den `gateway` per `depends_on: { migrate: { condition: service_completed_successfully } }` abwartet (Annahme A-HARD-03). Er läuft vor jedem Deployment einmal und beendet sich.
5. Abweichungen von `compose.reference.yaml`: engere `pids_limit` für `ingress`, `web` und `migrate` (dort einheitlich 256), `web` mit `/tmp` 8m statt 16m, zusätzliche Proxy-Pfade auf tmpfs bei `ingress`, neuer Dienst `migrate`. Sie sind Teil von ÄV-HARD-01 und ÄV-HARD-04.

## 5. Bauregeln

### 5.1 Pflichtregeln

1. **BR-01 Mehrstufig:** jedes Dockerfile hat mindestens eine Bau- und eine Endstufe. Das Endabbild entsteht aus der minimalen Basis und übernimmt nur Artefakte per `COPY --from=`.
2. **BR-02 Keine Bauwerkzeuge im Endabbild:** kein Compiler, keine Header, kein `uv`, `pip`, `npm`, `node` (ausser wo Laufzeit), `git`, `curl`, `wget`, keine Shell wo die Basis-Klasse es erlaubt.
3. **BR-03 Keine Paketmanager-Caches:** Caches nur als BuildKit-Cache-Mount (`--mount=type=cache`), nie in einer Schicht; keine Paketlisten des Betriebssystems im Endabbild.
4. **BR-04 Keine Geheimnisse in Schichten:** keine Geheimnisse in `ARG`, `ENV`, `COPY` oder Labels. Wird beim Bau ein Zugang benötigt (heute keiner vorgesehen), dann nur über `--mount=type=secret`. `.dockerignore` schliesst `.env*`, `secrets/`, `*.pem`, `*.key`, `.git/` aus.
5. **BR-05 Abhängigkeiten mit Hash gepinnt:** Python über Lockfile mit Hashes, Installation ohne neue Auflösung, abschliessend mit `--locked`, das bei veraltetem Lockfile abbricht (Charter H1: `uv`; uv-Dokumentation Docker-Integration, Abruf 15.12.2026); Frontend über Lockfile mit Integritätsprüfung (`npm ci`). Ein Bau ohne passendes Lockfile bricht ab. Hash-Verhalten der Werkzeuge: **UNVERIFIZIERT (Modellwissen)**, im Spike prüfen.
6. **BR-06 Basis per Digest:** jede `FROM`-Zeile referenziert `name@sha256:…`. Digest-Aktualisierung nur per Pull Request (wöchentlicher Neuaufbau, Infrastrukturplanung 12).
7. **BR-07 Abbild per Digest referenziert:** Compose, Release-Manifest und On-Prem-Bundle enthalten nur Digests; Tags dienen höchstens der Lesbarkeit in der Registry.
8. **BR-08 SBOM als Pflichtartefakt:** je Abbild eine maschinenlesbare SBOM (Format per ADR, z. B. SPDX oder CycloneDX), an den Digest gebunden und im Release-Manifest referenziert (Master v0.2 §04 Supply Chain, §08 Release Gate «SBOM für Kunden»).
9. **BR-09 Signatur als Pflichtartefakt:** jedes Abbild wird nach dem Push per Digest signiert (Schlüssel kurzlebig über CI-Identität `[Q36]`); Build-Provenance-Attestierung `[Q34]`. Signatur und Provenance entstehen nur in Stufe S6 auf `main`/Tags (Infrastrukturplanung 8.1).
10. **BR-10 Reproduzierbarkeit:** feste Zeitmarke (`SOURCE_DATE_EPOCH`), keine Zeitstempel oder Zufallswerte im Abbild; zwei Bauläufe aus demselben Commit liefern denselben Digest (Ziel; Abweichungen dokumentieren).
11. **BR-11 Metadaten:** OCI-Labels für Quelle, Revision, Version; keine personenbezogenen Daten, keine internen Hostnamen.
12. **BR-12 Inhaltsprüfung:** Image-Scan auf bekannte Schwachstellen in S5 (blockiert bei kritisch/hoch, Master v0.2 §11 SEC-01), Secret-Scan über alle Schichten, Prüfung auf setuid-Dateien und Schreibrechte des Laufzeitbenutzers.
13. **BR-13 Keine Modelle im Abbild:** `classifier` enthält keine Modellgewichte; Modelle kommen als separat signiertes Artefakt mit Manifest (Infrastrukturplanung 15) und werden read-only eingebunden. Kein Download zur Laufzeit (Master v0.2 §03).

### 5.2 Bauziele (Skizze, illustrativ, nicht ausgeführt)

```dockerfile
# apps/gateway/Dockerfile (sketch). Digests are placeholders.
# Build and runtime use the same venv path (/app/.venv) and the same
# interpreter path; venv scripts carry absolute paths.
FROM registry.example.test/base/python-build@sha256:<digest> AS build
WORKDIR /app
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=0
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project
COPY apps/gateway ./apps/gateway
COPY packages ./packages
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-editable \
 && python -m compileall -q /app/.venv

FROM build AS build-migrate
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-editable --group migrate

FROM registry.example.test/base/python-runtime@sha256:<digest> AS runtime
USER 10001:10001
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

FROM runtime AS gateway
COPY --from=build --chown=0:0 --chmod=0555 /app/.venv /app/.venv
ENTRYPOINT ["/app/.venv/bin/gateway-ai"]

FROM runtime AS migrate
COPY --from=build-migrate --chown=0:0 --chmod=0555 /app/.venv /app/.venv
COPY --chown=0:0 --chmod=0555 migrations /app/migrations
ENTRYPOINT ["/app/.venv/bin/gateway-ai-migrate"]
```

`gateway` und `migrate` sind Geschwister auf derselben Laufzeitbasis, nicht voneinander abgeleitet. Nur `migrate` erhält die Abhängigkeitsgruppe `migrate` und die Migrationsskripte. `--no-editable` ist nötig, weil das Endabbild den Quellbaum nicht enthält (uv-Dokumentation, Docker-Integration, https://docs.astral.sh/uv/guides/integration/docker/, Abruf 15.12.2026). Gruppenname, Einstiegspunkte und das Zusammenspiel von `--locked` mit Gruppen sind **Annahme** bzw. im Spike zu prüfen.

`migrate` als eigenes Bauziel aus demselben Lockfile hält Migrationswerkzeuge und das Migrationsgeheimnis vom laufenden Gateway fern. Ob Alembic im `gateway`-Ziel ganz fehlen kann, entscheidet DB-01 (OP-HARD-04).

## 6. Rohtext-Residuen auf Betriebsebene

Master v0.2 §02 Schritt 8 verlangt, Swap und Core Dumps zu deaktivieren; physisches RAM-Zeroing wird nicht garantiert.

| Nr. | Massnahme | Ebene | Nachweis (Checkliste) |
|---|---|---|---|
| R-01 | Core Dumps aus: `ulimits core: 0` je Container; Host `kernel.core_pattern=\|/bin/false`, `fs.suid_dumpable=0`; systemd-coredump `Storage=none`, `ProcessSizeMax=0` `[Q38]`; kein kdump. `core: 0` allein genügt nicht: Leitet `kernel.core_pattern` an ein Programm weiter (Pipe), wird `RLIMIT_CORE` nicht angewendet (man7 core(5), https://man7.org/linux/man-pages/man5/core.5.html, Abruf 15.12.2026). Die Host-Einstellung ist deshalb Pflicht | Container, Host | OPS-HARD-20, -21 |
| R-02 | Swap aus bzw. nicht nutzbar: kein Swap-Gerät, kein zram/zswap, kein Ruhezustand auf dem Host; `memswap_limit = mem_limit` je Container `[Q31]` | Host, Container | OPS-HARD-08, -22 |
| R-03 | tmpfs für temporäre Dateien: alle beschreibbaren Pfade sind tmpfs mit Grössengrenze; tmpfs liegt im RAM und kann ohne Host-Swap nicht auf Platte ausgelagert werden (**UNVERIFIZIERT (Modellwissen)**: Anrechnung von tmpfs auf `mem_limit`) | Container | OPS-HARD-05 |
| R-04 | Kein Absturzbericht an Dritte: keine Crash-Reporter, APM- oder Fehlerdienste (Master v0.2 §07 «kein Chat-Crash-Reporting»); keine Telemetrie-SDKs in den Abhängigkeiten; Telemetrie der Runtimes per Konfiguration aus und zusätzlich netzseitig unmöglich (kein Egress) | Abbild, Netz | OPS-HARD-23 |
| R-05 | Keine Tracebacks mit Inhalt in Logs: Fehlerbehandlung der Anwendung gibt nur Fehlercode und `request_id` aus; Python-Tracebacks ohne lokale Variablen; Debug-Logging der Runtimes aus | Anwendung, Abbild | OPS-HARD-24 |
| R-06 | Keine persistenten Prompt-/KV-Caches oder JIT-Caches auf Volumes (Master v0.2 §08 Local AI); Cache-Pfade der Klassifizierer-Runtime zeigen auf tmpfs oder sind deaktiviert | Abbild `classifier` | OPS-HARD-31 |
| R-07 | Keine Speicherabbilder und Paketmitschnitte ausserhalb Break-Glass (RB-12) | Betrieb | Prozess, kein CI-Schritt |

## 7. GPU-Laufzeit des Klassifizierers

Die Klassifizierer-Laufzeit braucht Zugriff auf eine GPU. Das erfordert Gerätedateien und Treiberbibliotheken des Hosts im Container. Bezeichner und Mechanismen der GPU-Integration (Container-Toolkit, Gerätenamen, Umgebungsvariablen) sind **UNVERIFIZIERT (Modellwissen)** und im Spike INFRA-01 gegen die eingesetzten Versionen zu prüfen.

### 7.1 Notwendige Abweichungen und ihre Begrenzung

| Nr. | Abweichung von der Baseline | Warum nötig | Begrenzung |
|---|---|---|---|
| G-01 | GPU-Gerätedateien im Container (Steuer-, Speicherverwaltungs- und Gerätedatei der zugewiesenen GPU) | Inferenz auf der GPU | genau eine GPU per Geräte-ID (`device_ids`), nie `count: all`; keine weiteren Geräte; kein `privileged`; kein `/dev`-Bind-Mount |
| G-02 | Treiberbibliotheken des Hosts werden beim Start eingebunden (Container-Toolkit) | Benutzerbibliotheken müssen zur Treiberversion des Hosts passen | nur Fähigkeiten `compute,utility`, nicht `graphics,video,display`; eingebundene Bibliotheken read-only; Treiberversion gepinnt (Infrastrukturplanung 12) und in der Kompatibilitätsmatrix |
| G-03 | Start-Hook des Toolkits läuft mit Host-Rechten vor dem Containerstart | Mechanismus der Geräteeinbindung | Toolkit-Version gepinnt und nur geplant aktualisiert; Konfiguration des Toolkits im Konfigurationsmanagement; nur der Dienst `classifier` erhält die GPU-Runtime, nicht als Standard-Runtime des Hosts |
| G-04 | grösseres `/dev/shm` (`shm_size`) | manche Runtimes nutzen Shared Memory | fester Wert (Annahme 1 GiB), tmpfs im RAM, `noexec` wo die Runtime es zulässt |
| G-05 | eventuell zusätzliche Gruppe für Gerätedateien | Rechte der Gerätedateien auf dem Host | nur numerische Gruppe per `group_add`, keine Capability; entfällt, wenn die Gerätedateien auf dem Host ohnehin für alle Benutzer les- und schreibbar sind (**UNVERIFIZIERT (Modellwissen)**, treiberabhängig) |
| G-06 | eventuell höheres `memlock`-Limit | angeheftete Speicherseiten für Transfers zur GPU | nur falls im Spike nachgewiesen nötig; fester Wert, keine `unlimited`-Angabe |

Unverändert bleiben auch beim Klassifizierer: Benutzer 10001, read-only Root, `cap_drop: [ALL]`, `no-new-privileges`, Seccomp-Standardprofil, `core: 0`, kein Egress und kein DNS nach aussen, Modell-Volume `:ro`, `memswap_limit = mem_limit`.

### 7.2 Weitere Regeln

1. **G-R1** GPU-Exklusivität: Klassifizierer und lokaler Generationsserver (F08) teilen keine GPU (Infrastrukturplanung 5.1). Ein Dienst pro GPU; alternativ hardwareseitige Partitionierung nur nach ADR-003.
2. **G-R2** GPU-Speicherbudget in der Runtime fest konfigurieren; `mem_limit` begrenzt den GPU-Speicher nicht (Infrastrukturplanung 5.1, **UNVERIFIZIERT (Modellwissen)**). Überschreitung führt zu Fehler und Ablehnung (fail closed, T16), nie zu einer Ausweichroute.
3. **G-R3** Runtime-Konfiguration: Prompt-Logging aus, Debug aus, persistente Caches aus, Telemetrie aus, kein Modell-Download, Bindung nur an das interne Netz `detect`. Falls die Runtime beim Start eine Schlüsseldatei oder Verwaltungsdaten im Benutzerverzeichnis anlegt (**UNVERIFIZIERT (Modellwissen)** für Ollama), liegt dieses Verzeichnis auf tmpfs `/home/app` und wird bei jedem Start neu erzeugt.
4. **G-R4** Kein Zugriff auf GPU-Verwaltungsfunktionen, die andere Prozesse auf der GPU sichtbar machen, ausser lesender Metrikabfrage durch den Host-Exporter (nur Metadaten). Die Fähigkeit `utility` aus G-02 stellt Verwaltungsbibliotheken bereit; sie bleibt nur, wenn die Runtime sie zur GPU-Erkennung braucht (Nachweis im Spike, OP-HARD-02), und ist nur wegen der GPU-Exklusivität (G-R1) vertretbar.
5. **G-R5** Neustart des Klassifizierers nach Abbild- oder Modellwechsel, damit kein Zustand aus früheren Läufen im Prozess verbleibt.

### 7.3 Restrisiken

| Nr. | Restrisiko | Wirkung | Umgang |
|---|---|---|---|
| RISK-HARD-01 | GPU-Speicher wird zwischen Prozessen nicht verlässlich gelöscht; Rohtext-Fragmente (Token-Einbettungen, KV-Cache) können nach Prozessende im GPU-Speicher verbleiben | Lesbar für einen späteren Prozess mit Zugriff auf dieselbe GPU | GPU exklusiv pro Dienst und Variante (I2/I3 eigene GPU); bei geteilter GPU (Variante `shared`) im TOM ausweisen (`bereitstellungsvarianten.md` OP-02) |
| RISK-HARD-02 | Kernel-Treiber der GPU ist zusätzliche Angriffsfläche aus dem Container heraus; Seccomp filtert Gerätebefehle nicht inhaltlich | Ausbruch aus dem Container bei Treiberschwachstelle | Treiber zeitnah patchen (Fristen Infrastrukturplanung 12), Klassifizierer ohne Egress, eigene VM bzw. eigener Host in Variante A |
| RISK-HARD-03 | Start-Hook und Treiberbibliotheken stammen vom Host, nicht aus dem signierten Abbild | Signatur und SBOM decken diese Teile nicht ab | Host-Pakete gepinnt und in Kompatibilitätsmatrix; Prüfsummen der Treiberpakete im Konfigurationsmanagement |
| RISK-HARD-04 | Rohtext liegt im Host-RAM des Klassifizierers und im RAM des Gateways (keine Garantie für RAM-Zeroing, Master v0.2 §02) | Zugriff durch kompromittierten Host oder Infrastrukturbetreiber | nicht durch Software lösbar; im Datenflussdiagramm und in den TOM ausweisen |

## 8. Checkliste OPS-HARD (Merge- und Release-Kriterium)

Spalte «Gate»: **M** = Merge-Kriterium (CI-Stufen S1–S5, Pflicht-Check im Pull Request), **R** = Release-Kriterium (S6–S10, Release-Gate RG-05/RG-12/RG-13), **H** = Host-Abnahme vor Freigabe einer Umgebung. Spalte «D1» = Pflicht auch für den Demo-Schnitt. Nachweise sind beschrieben, nicht ausgeführt; Werkzeugwahl per ADR. Der Stack-Test in S5 läuft im Profil `dev` ohne GPU (Infrastrukturplanung 8.2, GAP-INF-11): Laufzeitprüfungen am Klassifizierer gelten dort für `classifier-dev` mit demselben Abbild; GPU-spezifische Laufzeitprüfungen gehören in den vertrauenswürdigen GPU-Lauf auf `main` bzw. in die Host-Abnahme.

| ID | Prüfpunkt | Nachweisverfahren | Gate | D1 |
|---|---|---|---|---|
| OPS-HARD-01 | Endabbild läuft mit numerischem Nicht-Root-Benutzer | `docker image inspect --format '{{.Config.User}}' <digest>` liefert `10001:10001`; Compose-Policy-Check lehnt `user` 0/root und fehlendes `user` ab | M | ja |
| OPS-HARD-02 | Dienst läuft tatsächlich nicht als Root | im Stack-Test (S5) vom Host aus, weil die Abbilder keine Shell haben: `docker top <container> -o uid,pid,comm` zeigt für alle Prozesse UID 10001, keine UID 0 | M | ja |
| OPS-HARD-03 | Root-Dateisystem read-only | `docker inspect` Feld `HostConfig.ReadonlyRootfs` = true je Dienst; Schreibversuch nach `/app` im Stack-Test scheitert | M | ja |
| OPS-HARD-04 | Anwendungscode nicht durch Laufzeitbenutzer änderbar | Image-Scan: keine Datei unter `/app` im Besitz von 10001 oder mit Schreibrecht für Gruppe/Andere | M | ja |
| OPS-HARD-05 | Nur gelistete tmpfs-Pfade beschreibbar, mit `noexec,nosuid,nodev` und Grösse | Compose-Policy-Check gegen Tabelle Abschnitt 4; `docker inspect` Feld `HostConfig.Tmpfs` | M | ja |
| OPS-HARD-06 | Alle Capabilities entfernt, keine hinzugefügt | `docker inspect` `HostConfig.CapDrop` = `[ALL]`, `CapAdd` leer; vom Host aus `/proc/<pid>/status` jedes Containerprozesses (PID über `docker top`): `CapEff` und `CapBnd` = `0000000000000000` | M | ja |
| OPS-HARD-07 | `no-new-privileges` gesetzt, Seccomp nicht `unconfined`, kein `privileged`, keine Host-Namespaces | Compose-Policy-Check; `docker inspect` `HostConfig.SecurityOpt`, `Privileged`, `PidMode`, `NetworkMode`, `IpcMode`, `UTSMode`, `UsernsMode` | M | ja |
| OPS-HARD-08 | CPU-, RAM-, PID-Limits gesetzt; `memswap_limit` = `mem_limit` | Compose-Policy-Check; `docker inspect` `HostConfig.Memory` = `HostConfig.MemorySwap`, `NanoCpus` > 0, `PidsLimit` > 0 | M | ja |
| OPS-HARD-09 | Kein Docker-/Containerd-Socket und keine unerlaubten Host-Pfade gemountet | Compose-Policy-Check auf `volumes`; `docker inspect` `Mounts` enthält nur Modellverzeichnis (ro), Secrets, Configs, `pg_data` | M | ja |
| OPS-HARD-10 | Alle Abbilder per Digest referenziert, keine Tags | Policy-Check: jede `image:`-Zeile enthält `@sha256:` (vgl. `compose-aufbau.md` Abschnitt 7); Release-Manifest nur Digests | M | nein (A-HARD-05) |
| OPS-HARD-11 | Basisabbilder per Digest gepinnt | Dockerfile-Lint: jede `FROM`-Zeile enthält `@sha256:` | M | ja |
| OPS-HARD-12 | Mehrstufiger Bau, Endabbild aus minimaler Basis | Dockerfile-Lint: mindestens zwei Stufen; Endstufe `FROM` aus freigegebener Basisliste | M | ja |
| OPS-HARD-13 | Keine Bauwerkzeuge, Paketmanager oder Shell im Endabbild (soweit Basis-Klasse) | SBOM- bzw. Dateilisten-Prüfung des Endabbilds gegen Sperrliste (`gcc`, `pip`, `uv`, `npm`, `git`, `curl`, `wget`, `sh`) | M | ja |
| OPS-HARD-14 | Keine Paketmanager-Caches im Endabbild | Dateilisten-Prüfung: keine Cache-Verzeichnisse von `uv`, `pip`, `npm`, Paketlisten des Betriebssystems | M | nein |
| OPS-HARD-15 | Keine Geheimnisse in Schichten, Umgebung oder Labels | Secret-Scan über alle Schichten und die Abbild-Konfiguration (`docker history --no-trunc`, `Config.Env`, `Config.Labels`); Dockerfile-Lint gegen `ARG`/`ENV` mit Geheimnisnamen | M | ja |
| OPS-HARD-16 | Abhängigkeiten mit Hash gepinnt, Installation ohne Auflösung | CI bricht ab, wenn Lockfile fehlt oder veraltet ist (abschliessende Installation mit `--locked`; `--frozen` prüft die Aktualität nicht und ist nur für den Vorab-Schritt ohne Projektdateien zulässig); Lockfile enthält für jedes Paket einen Hash | M | ja |
| OPS-HARD-17 | Keine setuid/setgid-Dateien im Endabbild | Image-Scan: Suche nach Dateien mit Modus 4000/2000 ergibt 0 | M | nein |
| OPS-HARD-18 | Image-Scan ohne offene kritische/hohe Schwachstellen | S5-Bericht; Ausnahme nur mit befristeter, begründeter Freigabe durch Security Engineer | M | nein |
| OPS-HARD-19 | SBOM je Abbild vorhanden, an Digest gebunden, im Release-Manifest referenziert | S6 erzeugt SBOM; Release-Prüfung vergleicht Digest in SBOM-Attestierung mit Manifest | R | nein |
| OPS-HARD-20 | Core Dumps im Container aus | `docker inspect` `HostConfig.Ulimits` enthält `core` = 0; vom Host aus `/proc/<pid>/limits` der Containerprozesse «Max core file size» = 0. Wirkt nur zusammen mit OPS-HARD-21 (Pipe-Handler ignorieren das Limit, R-01) | M | ja |
| OPS-HARD-21 | Core Dumps auf dem Host aus | Host-Abnahme: `sysctl kernel.core_pattern` = `\|/bin/false`, `sysctl fs.suid_dumpable` = 0, `coredump.conf` mit `Storage=none`, `ProcessSizeMax=0`; Canary-Absturztest (T08 «crash path») hinterlässt keine Datei | H | nein |
| OPS-HARD-22 | Swap auf dem Host nicht nutzbar | Host-Abnahme: `swapon --show` leer, kein zram/zswap aktiv, Ruhezustand deaktiviert; Metrik Swap-Status mit Alarm | H | nein |
| OPS-HARD-23 | Kein Absturzbericht oder Telemetrie an Dritte | SBOM-Prüfung gegen Sperrliste von Crash-/APM-/Telemetrie-Paketen; Egress-Test T07/T19 zeigt keinen Verbindungsversuch | M | ja |
| OPS-HARD-24 | Keine Rohtexte in Fehlerausgaben und Logs | Canary-Test T08: synthetischer Canary in Anfrage, erzwungener Fehler; Suche in Container-Logs, Journal und `/tmp` ergibt 0 Treffer | M | ja |
| OPS-HARD-25 | Signatur je Abbild vorhanden und mit erwarteter Identität prüfbar | Release-Prüfung und Deploy-Dienst auf dem Host prüfen Signatur und Signatur-Identität (Repository, Workflow, Ref) vor dem Start `[Q36]`; ohne gültige Signatur kein Start | R | nein |
| OPS-HARD-26 | Build-Provenance-Attestierung vorhanden | Release-Prüfung verifiziert Attestierung je Digest `[Q34]`; On-Prem offline mit vorab übergebenem Vertrauensanker | R | nein |
| OPS-HARD-27 | Kein Modell im Abbild, Modell-Volume read-only | Dateilisten-Prüfung `classifier` (keine Gewichtsdateien); `docker inspect` Mount `/models` mit `RW` = false | M | nein |
| OPS-HARD-28 | GPU-Zugriff auf genau eine GPU per Geräte-ID begrenzt | statisch: Compose-Policy-Check, nur `classifier` hat Gerätereservierung, mit `device_ids`, ohne `count`; Laufzeit: im vertrauenswürdigen GPU-Lauf bzw. bei der Host-Abnahme sichtbare GPU-Anzahl im Container = 1 | M (statisch), H (Laufzeit) | nein |
| OPS-HARD-29 | GPU-Fähigkeiten auf `compute,utility` begrenzt, keine weiteren Geräte | statisch: Compose-Policy-Check der Gerätefähigkeiten und `devices:`; Laufzeit: `docker inspect` `HostConfig.DeviceRequests` nur die zugewiesene GPU, `HostConfig.Devices` ohne weitere Geräte | M (statisch), H (Laufzeit) | nein |
| OPS-HARD-30 | Klassifizierer ohne Egress und ohne DNS nach aussen | Stack-Test: TCP- und DNS-Canary aus `classifier` scheitert (T19, Infrastrukturplanung 5.4) | M | nein |
| OPS-HARD-31 | Keine persistenten Prompt-/KV-/JIT-Caches | Dateilisten-Prüfung nach Testlauf: Cache-Pfade nur unter tmpfs; kein beschreibbares Volume am `classifier` | M | nein |
| OPS-HARD-32 | `migrate` läuft einmalig, nur im Netz `data`, mit eigener DB-Rolle | Compose-Policy-Check (`restart: "no"`, Netze, Secret `db_migrate_password` nur hier); `gateway` startet erst nach erfolgreichem Abschluss | M | nein |
| OPS-HARD-33 | Bau reproduzierbar | nächtlicher Lauf baut denselben Commit zweimal und vergleicht Digests; Abweichung erzeugt Ticket (kein Merge-Blocker bis BR-10 erreicht ist) | R | nein |

Ein fehlgeschlagener Pflichtpunkt blockiert Merge bzw. Release. Es gibt keinen Schalter, der einen Punkt überspringt; Ausnahmen nur als befristete, dokumentierte Freigabe durch Security Engineer und Tech Lead (vier Augen) mit Ticket.

## 9. Änderungsvorschläge

| Nr. | Änderungsvorschlag | Begründung |
|---|---|---|
| ÄV-HARD-01 | Neuer Compose-Dienst `migrate` als einmaliger Auftrag mit eigenem Bauziel und eigener DB-Rolle (ergänzt `compose-aufbau.md`, löst dort OP-CMP-04 teilweise) | Migrationsrechte und -geheimnis gehören nicht in den laufenden Prozess mit Rohtext (Master v0.2 §05 «Migration über getrennte Rolle») |
| ÄV-HARD-02 | Master v0.2 §08 «read-only root FS wenn möglich» für alle projekteigenen Abbilder als Pflicht lesen; einzige Ausnahme `pg_data` | Infrastrukturplanung 5.1 und Compose-Referenz setzen read-only bereits überall; «wenn möglich» würde Ausnahmen ohne Begründung erlauben |
| ÄV-HARD-03 | Infrastrukturplanung 8.1 S5 um die OPS-HARD-Punkte mit Gate M ergänzen; RG-13 um OPS-HARD-21/-22 | macht die Checkliste zum verbindlichen CI- und Release-Kriterium |
| ÄV-HARD-04 | `compose.reference.yaml` anpassen: beim Klassifizierer `shm_size` ergänzen (`/home/app` ist dort bereits vorhanden) und GPU per `device_ids` statt `count: 1`; zudem die engeren Werte aus Abschnitt 4 übernehmen (`pids_limit` für `ingress`, `web`, `migrate`; `/tmp` 8m bei `web`; Proxy-Pfade bei `ingress`) | `count: 1` wählt eine beliebige GPU; auf Hosts mit Klassifizierer und Generationsserver muss die Zuordnung fest sein (G-R1). Engere Grenzen verkleinern die Angriffs- und Residuenfläche |

## 10. Annahmen

1. **A-HARD-01** Für Python, Reverse Proxy und statische Auslieferung existieren minimale Basisabbilder ohne Shell, die als unprivilegierter Benutzer laufen; Auswahl und Lizenzprüfung im Supply-Chain-Track.
2. **A-HARD-02** Die gewählte Klassifizierer-Runtime (ADR-003) läuft mit read-only Root, ohne Capabilities und mit Caches auf tmpfs. Trifft das nicht zu, wird die Runtime gewechselt oder eine eigene Abweichung als Änderungsvorschlag begründet, nicht die Baseline still gelockert.
3. **A-HARD-03** Compose unterstützt `service_completed_successfully` für den Migrationsauftrag (**UNVERIFIZIERT (Modellwissen)**).
4. **A-HARD-04** Ressourcenwerte sind Startwerte aus `compose-aufbau.md` ohne Messung.
5. **A-HARD-05** Für D1 genügt ein einziges Abbild (`gateway` inkl. gebauter Oberfläche) mit den D1-Punkten aus Abschnitt 8; Signatur und SBOM sind für D1 empfohlen, aber kein Demo-Blocker, weil D1 nicht produktiv deployt wird. Ein nur lokal gebautes Abbild hat keinen Registry-Digest; OPS-HARD-10 gilt für D1 deshalb erst, wenn das Demo-Abbild aus einer Registry bezogen wird. Die SQLite-Datei von D1 braucht einen Schreibpfad: entweder ein benanntes Volume als einzige D1-Ausnahme zu B-06 oder tmpfs mit Datenverlust beim Neustart (OP-HARD-06).

## Offene Punkte

| Nr. | Offener Punkt | Abhängigkeit |
|---|---|---|
| OP-HARD-01 | Konkrete Basisabbilder und Werkzeuge (SBOM-Format, Signatur, Dockerfile-Lint, Image-Scan, Compose-Policy-Check) per ADR festlegen und Lizenzen prüfen | Supply-Chain-Track, SEC-01 |
| OP-HARD-02 | GPU-Abweichungen G-01 bis G-06 im Spike nachweisen: tatsächlich nötige Gerätedateien, Gruppe, `memlock`, `shm_size`, Fähigkeit `utility`, Verhalten der Runtime bei read-only Root und bei `noexec` auf `/tmp` (falls die Runtime Hilfsprogramme in ein temporäres Verzeichnis entpackt und dort startet, **UNVERIFIZIERT (Modellwissen)**) | INFRA-01, ADR-003 |
| OP-HARD-03 | Eigenes Seccomp-Profil für `gateway` und `classifier` statt Standardprofil prüfen (Aufwand gegen Nutzen) | Security Engineer |
| OP-HARD-04 | Ob Migrationswerkzeuge im `gateway`-Abbild ganz fehlen und wie Rollback-Migrationen laufen | DB-01, ADR-005, RB-06 |
| OP-HARD-05 | Umgang mit RISK-HARD-01 (GPU-Speicherresiduen) bei gemeinsam genutzter GPU in Variante `shared` entscheiden | ADR-003, `bereitstellungsvarianten.md` OP-02 |
| OP-HARD-06 | Schreibpfad der SQLite-Datei im Demo D1: benanntes Volume (Ausnahme zu B-06, nur synthetische Metadaten) oder tmpfs (kein Fortbestand nach Neustart); Empfehlung: benanntes Volume, im D1-Umsetzungsauftrag festhalten | D1-Umsetzung, Charter §13 |

Auswirkungen auf das Backlog: INFRA-04 (CI-Gate) übernimmt die OPS-HARD-Punkte mit Gate M; die Release-Pipeline (S6–S10) übernimmt Gate R; die Host-Abnahme (H) gehört in das Installations- und Upgrade-Runbook (RB-06, RB-14).
