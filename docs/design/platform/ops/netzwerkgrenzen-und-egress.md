# Netzwerkgrenzen und ausgehende Verbindungen

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §02 (Request Lifecycle Schritt 6, Trust Boundaries), §04 (SSRF / Exfiltration), §06 (Fehlervertrag), §08 (Baseline «separate Egress-Policy nur für Router», Local AI Deployment, Beobachtbarkeit), T07, T15, T19

Kein produktiver Betrieb ohne Freigabe. Dieses Dokument bereitet den Betrieb vor; nichts davon ist aufgebaut oder gemessen.

## 1. Zweck und Abgrenzung

| Thema | Hier | Woanders |
|---|---|---|
| Zonen, erlaubte Flüsse, Durchsetzung auf Netz-, Proxy-, Firewall- und DNS-Ebene | ja | – |
| Schema und Pflege der Erlaubnisliste für ausgehende Hosts | ja | – |
| Betriebliche Prüfschritte für T07, T15, T19 | ja | Testfälle im Detail: `docs/quality/` |
| Applikationsseitige SSRF-Prüfung (Regeln P-05, P-06, P-13, Annahme A2, Fehlerklasse `ProviderEgressDenied`) | nur Verweis | Teilbereich prov-core: `docs/design/providers/port-provider-adapter-und-fehlerklassen.md` |
| Zonen Z1–Z7, Flüsse F01–F14, Egress-Klassen E1–E4 | übernommen, konkretisiert | `docs/infrastructure/infrastrukturplanung.md` 3.1, 3.4, 3.5, 5.3 |
| Compose-Netze und Dienste | übernommen | `compose-aufbau.md`, `compose.reference.yaml` |

## 2. Zonen

| Zone | Dienste (Compose) | Compose-Netze | Aussenzugang |
|---|---|---|---|
| Z1 Ingress | `ingress` | `public`, `edge` | nur eingehend 443/tcp; keine neuen ausgehenden Verbindungen |
| Z2 App | `gateway`, `web`, `router` | `edge`, `detect`, `data`, `route`, `egress_idp` (gateway), `egress_rt` (router) | keiner direkt; nur über Z6 |
| Z3 Inferenz | `classifier`; On-Premises zusätzlich Generationsserver `gen` (eigenes Netz `gen_net`, Annahme) | `detect` bzw. `gen_net` | keiner |
| Z4 DB | `postgres` | `data` | keiner |
| Z5 Zähler | `valkey` | `data` | keiner |
| Z6 Egress | `egress-proxy` (pilot), `egress-proxy-dev` (dev) | `egress_rt`, `egress_idp`, `egress_ext` bzw. `provider_sim` | einziger Dienst mit Aussenroute, nur 443/tcp |
| Z7 Management | Metriken, Logs, Backup, KMS, Bastion (ausserhalb Compose) | Host-Ebene | Plattform-Egress E3, nie aus App-Containern |

```mermaid
flowchart LR
  subgraph EXT["Extern"]
    CL["Clients"]
    PRV["Freigegebene Anbieter-Hosts<br/>(Erlaubnisliste E1)"]
    IDP["IdP-Hosts (E2)"]
    KMS["KMS-Endpunkt (E4, nur A)"]
  end
  subgraph Z1["Z1 Ingress"]
    IN["ingress"]
  end
  subgraph Z2["Z2 App"]
    WEB["web"]
    GW["gateway<br/>Rohtext nur im RAM"]
    RT["router<br/>nur transformierte Payload"]
  end
  subgraph Z3["Z3 Inferenz: kein Egress"]
    CLS["classifier"]
  end
  subgraph Z45["Z4 / Z5: kein Egress"]
    PG[("postgres")]
    VK[("valkey")]
  end
  subgraph Z6["Z6 Egress"]
    EP["egress-proxy<br/>:3128 Router-Liste<br/>:3129 IdP-Liste"]
  end
  CL -->|"F01 443/tcp"| IN
  IN -->|"F02 edge"| GW
  IN -->|"F02b edge"| WEB
  GW -->|"F03 detect :8090"| CLS
  GW -->|"F04/F05 data"| PG
  GW --> VK
  GW -->|"F06 route :8081"| RT
  RT -->|"F07/F10 egress_rt :3128"| EP
  GW -->|"F09 egress_idp :3129"| EP
  EP -->|"egress_ext 443/tcp"| PRV
  EP --> IDP
  EP --> KMS
  GW -.->|"verboten V04"| PRV
  CLS -.->|"verboten V01"| EXT
```

## 3. Flussmatrix

Grundregel: **Alles, was nicht als «erlaubt» gelistet ist, ist verboten** und wird auf mindestens zwei Schichten (Abschnitt 4) blockiert. Ports sind Vorschläge und in IaC/Compose als Variablen geführt.

| Nr. | Quelle → Ziel | Port | Zweck | Pilot (A, Compose) | On-Prem (B) |
|---|---|---|---|---|---|
| F01 | Client → `ingress` | 443/tcp (dev: 127.0.0.1:8443) | Data Plane, Control Plane, Webchat | erlaubt | erlaubt (Kundennetz) |
| F02 | `ingress` → `gateway` | 8080/tcp | Weiterleitung nach TLS-Terminierung | erlaubt | erlaubt |
| F02b | `ingress` → `web` | Web-Port (Variable) | statische Oberfläche | erlaubt | erlaubt |
| F03 | `gateway` → `classifier` | 8090/tcp | Klassifikation, Rohtext nur im RAM | erlaubt | erlaubt |
| F04 | `gateway` → `postgres` | 5432/tcp, TLS | Metadaten, Policies, Audit | erlaubt | erlaubt |
| F05 | `gateway` → `valkey` | 6379/tcp, Auth | Zähler | erlaubt | erlaubt |
| F06 | `gateway` → `router` | 8081/tcp | transformierte Allowlist-Payload | erlaubt | erlaubt |
| F07 | `router` → `egress-proxy` :3128 → Anbieter-Host | 3128/tcp, dann 443/tcp | freigegebene externe Route (E1) | erlaubt, nur Einträge der Router-Liste | nur mit Profil `external-route` |
| F08 | `router` → Generationsserver | Runtime-Port | lokale Route | nicht im Pilot | erlaubt |
| F09 | `gateway` → `egress-proxy` :3129 → IdP-Host | 3129/tcp, dann 443/tcp | OIDC Discovery, JWKS, Token-Tausch (E2) | erlaubt, sobald ADR-002 entschieden; D1 ohne IdP | Kunden-IdP, eigener Eintrag |
| F10 | `router` → `egress-proxy` :3128 → KMS | 3128/tcp, dann 443/tcp | Provider-Schlüssel entpacken (E4) | erlaubt, falls KMS des Hosters | entfällt (lokal) |
| F11 | Z7 → alle Zonen | Metrik-Ports, 22/tcp über Bastion | Scrape, Administration | erlaubt (Host-Ebene) | Kundenbetrieb |
| F12 | Backup-Job → `postgres` → Backup-Ziel | 5432/tcp, 443/tcp | verschlüsselte Sicherungen | erlaubt (Host-Ebene) | Kundenziel |
| F13 | Hosts → NTP, Paketquellen, Registry | 123/udp, 443/tcp | Plattform-Egress E3 | erlaubt, nur Host | nur NTP |
| F14 | `router` → `postgres` | 5432/tcp, nur lesende Rolle | Schlüssel-Chiffrat lesen | offen (ADR, E-03) | offen (ADR) |
| F15 | `egress-proxy-dev` → `fake-provider` | 443/tcp im Netz `provider_sim` | Simulation ohne Internet | nur dev | nur dev / Abnahme |

| Nr. | Ausdrücklich verboten | Durchgesetzt durch |
|---|---|---|
| V01 | `classifier` → irgendwohin ausser Antwort an `gateway` (inklusive DNS, Modell-Download, Telemetrie) | Netz `detect` intern, Host-Firewall, DNS-Sperre |
| V02 | Generationsserver → irgendwohin ausser Antwort an `router` | eigenes internes Netz, Host-Firewall |
| V03 | `postgres`, `valkey` → Internet oder andere Zonen | Netz `data` intern, Host-Firewall |
| V04 | `gateway` → Anbieter-Host (direkt oder über Listener :3128) | kein Netz zu :3128, Proxy-Liste :3129 ohne Anbieter-Hosts |
| V05 | `router` → IdP-Host, `router` → `classifier`, `router` → `postgres` (solange F14 offen) | Proxy-Liste :3128, kein gemeinsames Netz |
| V06 | `gateway` → Internet ohne Proxy | nur interne Netze |
| V07 | `ingress` → `postgres`, `classifier`, `router`, Internet | Netzmitgliedschaft, Host-Firewall (Netz `public`: keine neuen ausgehenden Verbindungen) |
| V08 | `web` → irgendwohin | nur Netz `edge`, statische Auslieferung |
| V09 | jeder Container → Metadaten-Endpunkt der Infrastruktur, Link-Local, Host-Dienste (SSH, Exporter, Resolver) | Host-Firewall, Proxy-Sperrliste (Abschnitt 6) |
| V10 | `egress-proxy` → Ziel ausserhalb der Liste, anderer Port als 443, IP-Literal | Proxy-Regeln, Host-Firewall |
| V11 | Client → Z2–Z7 direkt | nur `ingress` veröffentlicht einen Port (N-01) |

## 4. Durchsetzung in Schichten

Jede Schicht blockiert für sich. Fällt eine Schicht aus oder ist falsch konfiguriert, darf keine andere Schicht deshalb öffnen (kein Fail-open).

| Schicht | Mechanismus | Compose-Pilot | On-Premises | Fällt aus → |
|---|---|---|---|---|
| S1 Anwendung | Einziger HTTP-Client im `router`; Ziel nur aus `ProviderTarget` der Routenkonfiguration; Abgleich gegen Erlaubnisliste vor dem Verbindungsaufbau; keine Redirects (prov-core P-05, P-06) | identisch | identisch | Anfrage ohne Verbindung abgelehnt |
| S2 Egress-Proxy | Nur `CONNECT` auf exakt gelistete FQDN:443; je Listener eigene Liste; kein TLS-Aufbruch; Sperrliste privater Bereiche nach Auflösung | `egress-proxy` am Netz `egress_ext` | nur mit Profil `external-route` für E1; E2 auf Kunden-IdP beschränkt | externe Route und Anmeldung stehen |
| S3 Topologie | Nur `egress-proxy` hängt an einem nicht internen Netz; alle anderen Netze `internal: true` | `compose.reference.yaml` | gleiche Datei, Erweiterung um `gen_net` | – (statisch) |
| S4 Host-Firewall bzw. Netzrichtlinie | Default-Deny für weitergeleiteten Verkehr aller Container-Bridges; erlaubt nur Subnetz `egress_ext` → 443/tcp; Eingangsregeln des Hosts sperren Container → Host-Dienste | iptables-Kette `DOCKER-USER` oder nftables-Tabelle (Infrastrukturplanung 5.3 Punkt 3) | wie Pilot; zusätzlich Perimeter-Firewall des Kunden | Default-Deny bleibt (Regelsatz verliert nie die Drop-Policy) |
| S5 Plattform-Firewall | Security Groups o. ä. des Hosters je VM | nur Variante A, falls angeboten | Kunden-Perimeter | S4 trägt allein |
| S6 DNS | Externe Auflösung nur im Proxy; Host-Firewall sperrt 53/udp, 53/tcp, 853/tcp aus allen Bridges ausser `egress_ext`; Docker Engine mit Korrektur zu CVE-2024-29018 (Infrastrukturplanung `[Q39]`) | identisch | Resolver des Kunden nur für Proxy und Host | keine externe Auflösung |

Regeln zur Durchsetzung:

1. **EG-01** Der Router erhält die Proxy-Adresse als ausdrücklichen Konfigurationswert (`EGRESS_PROXY_URL`), nicht über die Prozessumgebung (`HTTPS_PROXY`). **Änderungsvorschlag ÄV-EG-01:** `compose.reference.yaml` setzt heute `HTTPS_PROXY` für den Router; prov-core P-13 verbietet die Auswertung von Proxy-Variablen aus der Umgebung. Beides ist auf `EGRESS_PROXY_URL` zu vereinheitlichen; fehlt der Wert, startet der Router nicht.
2. **EG-02** Das Gateway hat keinen HTTP-Client ausser dem Auth-Modul (F09). Ein Architekturtest im CI verbietet weitere Clients (Infrastrukturplanung 5.3 Punkt 6).
3. **EG-03** Die Host-Firewall wird aus dem Konfigurationsmanagement geschrieben; ihr Backend (iptables oder nftables) ist festgeschrieben und wird nach jedem Upgrade der Container-Runtime geprüft (Infrastrukturplanung 5.3 Punkt 3).
4. **EG-04** Keine Schicht kennt einen Schalter, der sie umgeht (kein `EGRESS_ENFORCE=false`, kein Wildcard-Eintrag, kein «Durchlass bei Proxy-Ausfall»).
5. **EG-05** Die Startprüfung `START_EGRESS_PROFILE` (`bereitstellungsvarianten.md` 7.1) lehnt den Start ab bei Wildcards, IP-Literalen, Port ≠ 443, Einträgen der falschen Klasse je Listener und ungültigem Schema der Erlaubnisliste.

## 5. Erlaubnisliste für ausgehende Hosts

### 5.1 Konfigurationsschema (Entwurf)

Datei je Umgebung: `config/egress-allowlist.<env>.yaml`, eingebunden als Compose-`config` (nur lesend). Hostnamen unten sind **Platzhalter** mit der reservierten Endung `.example`; echte Anbieter-Hosts werden erst nach Prüfung mit Quelle eingetragen.

```yaml
schema_version: 1
environment: pilot                 # dev | ci | staging | pilot | production
deployment_variant: shared         # shared | dedicated | onprem
ip_family: ipv4                    # ipv4 | dual (dual only after ADR, see R-EG-08)
listeners:
  router:                          # :3128, network egress_rt
    - id: e1-anbieter-a-api
      egress_class: E1
      host: api.anbieter-a.example # PLACEHOLDER, exact FQDN, lowercase, no wildcard
      port: 443
      purpose: "chat completions, route alias approved-general"
      route_refs: [route-anbieter-a-general]
      host_status: verified        # verified | unverified (unverified: never loadable)
      source_url: "<official provider documentation URL>"
      verified_on: 2026-12-15
      approved_by_role: security-engineer
      change_ref: "CHG-0000"
      review_due: 2027-03-15
    - id: e4-kms
      egress_class: E4
      host: kms.hoster.example     # PLACEHOLDER
      port: 443
      purpose: "unwrap provider key"
      route_refs: []
      host_status: verified
      source_url: "<hoster documentation URL>"
      verified_on: 2026-12-15
      approved_by_role: security-engineer
      change_ref: "CHG-0001"
      review_due: 2027-03-15
  idp:                             # :3129, network egress_idp
    - id: e2-idp
      egress_class: E2
      host: login.idp.example      # PLACEHOLDER, from ADR-002
      port: 443
      purpose: "OIDC discovery, JWKS, token exchange"
      route_refs: []
      host_status: verified
      source_url: "<IdP documentation URL>"
      verified_on: 2026-12-15
      approved_by_role: security-engineer
      change_ref: "CHG-0002"
      review_due: 2027-03-15
```

| Feld | Pflicht | Regel |
|---|---|---|
| `schema_version` | ja | bekannte Version, sonst kein Start |
| `environment`, `deployment_variant` | ja | muss zu `GATEWAY_ENV` und Variante passen; Fake-Host `fake-provider.internal.test` nur in `dev`/`ci` |
| `ip_family` | ja | `ipv4` als Standard (Annahme A-EG-02) |
| `listeners.router[]` | ja (darf leer sein) | nur Klassen E1, E4; bei `onprem` ohne `external-route` leer |
| `listeners.idp[]` | ja (darf leer sein) | nur Klasse E2 |
| `id` | ja | eindeutig, kebab-case, stabil über Änderungen |
| `host` | ja | exakter FQDN, kleingeschrieben, ohne abschliessenden Punkt, IDN als A-Label, keine IP-Literale, kein `*` |
| `port` | ja | nur `443` |
| `purpose`, `route_refs` | ja | E1: mindestens eine Route aus der Routenkonfiguration des Routers |
| `host_status`, `source_url`, `verified_on` | ja | ausserhalb der Dokumentation nur `verified`; Quelle ist offizielle Dokumentation des Anbieters |
| `approved_by_role`, `change_ref` | ja | Rolle, keine Personennamen |
| `review_due` | ja | höchstens 90 Tage nach `verified_on` (Annahme A-EG-03) |

### 5.2 Pflege, Freigabe und Audit

| Schritt | Wer (Rolle) | Nachweis |
|---|---|---|
| Antrag (neuer Host, Änderung, Entfernung) | Platform Operator; bei `onprem` Kunden-Administration | Änderung im Konfigurations-Repository mit `change_ref` |
| Fachprüfung E1: Anbieter und Route freigegeben (§09 «Vor Providerfreigabe dokumentieren») | Privacy Owner | Verweis auf Providerfreigabe |
| Technische Freigabe (zweite Person, Vier-Augen) | Security Engineer | Review im Pull Request |
| Ausrollen | Pipeline mit manueller Freigabe (Infrastrukturplanung 8) | Deploy-Protokoll |
| Laufzeit-Audit | Proxy | protokolliert beim Start `allowlist_digest` (SHA-256 der Datei) und Anzahl Einträge je Listener; Metrik `egress_allowlist_info{digest_short, listener}` |
| Drift-Prüfung | Management-Zone, täglich | Digest im Betrieb = freigegebener Digest; sonst Alarm «Härtung verletzt» |
| Ablauf | automatisch | 14 Tage vor `review_due` Ticket; nach Ablauf wird der Eintrag nicht mehr geladen (Route nicht verfügbar, fail closed) |

Regeln:

1. **R-EG-01** Eine externe Route funktioniert nur, wenn drei Freigaben übereinstimmen: Eintrag in der Erlaubnisliste, Route in der Routenkonfiguration des Routers, Freigabe der Route in der Control Plane (gleiche Logik wie `bereitstellungsvarianten.md` R-03).
2. **R-EG-02** Startabgleich im Router: Jede Route braucht einen passenden Eintrag (`host`, `port`); fehlt er, ist die Route `unavailable`. Einträge ohne Route erzeugen ein Ticket und werden entfernt.
3. **R-EG-03** Mandantenbezogene Einschränkungen liegen in der Control Plane (`model_routes`), nicht im Proxy. Bei `shared` ist die Liste die Vereinigung aller freigegebenen Routen; bei `dedicated` nur die Routen dieses Kunden.

## 6. Weiterleitungen, DNS, IPv6, private Adressbereiche, Metadaten

1. **R-EG-04 Weiterleitungen.** S1 folgt keinem Status 3xx (prov-core P-06). Der Proxy tunnelt nur `CONNECT` und kann keine HTTP-Weiterleitung ausführen; jeder neue Host erfordert ein neues `CONNECT` und wird erneut gegen die Liste geprüft. `ingress` hat nur feste Upstreams (`gateway`, `web`), keine dynamischen Ziele.
2. **R-EG-05 CONNECT-Ziel.** Nur `host:443` mit exakter Übereinstimmung nach Normalisierung (Kleinschreibung, ohne abschliessenden Punkt, A-Label). Abgelehnt: IP-Literale, Ports ≠ 443, Benutzerangaben, Prozentkodierung im Host.
3. **R-EG-06 DNS-Auflösung.** Nur der Proxy löst externe Namen auf, über den konfigurierten Resolver (Hoster bzw. Kunde), kein DNS über HTTPS. Jede aufgelöste Adresse wird gegen die Sperrliste geprüft; enthält das Ergebnis eine gesperrte Adresse, wird abgelehnt. Verbunden wird mit genau der geprüften Adresse, ohne zweite Auflösung (Schutz gegen DNS-Rebinding). NXDOMAIN oder Resolver-Fehler: Ablehnung.
4. **R-EG-07 Container-DNS.** Container ausser dem Proxy lösen nur Dienstnamen des eigenen internen Netzes auf. Externe Namen sind für sie nicht auflösbar (S6).
5. **R-EG-08 IPv6.** Compose-Netze ohne `enable_ipv6`; Host-Firewall mit Default-Deny auch für IPv6 aus allen Bridges. Der Proxy verwendet im Pilot nur A-Records (`ip_family: ipv4`). `dual` erst nach ADR und mit identischer Sperrliste für IPv6.
6. **R-EG-09 Abgebildete Adressen.** IPv4-mapped (`::ffff:0:0/96`) und NAT64 (`64:ff9b::/96`, `64:ff9b:1::/48`) werden auf die eingebettete IPv4-Adresse zurückgeführt und dann geprüft.
7. **R-EG-10 Metadaten-Endpunkte.** Der Metadaten-Endpunkt vieler Cloud-Hoster liegt auf `169.254.169.254` (UNVERIFIZIERT (Modellwissen), je Hoster prüfen). Er ist durch die Sperre von `169.254.0.0/16` und `fe80::/10` abgedeckt; zusätzlich sperrt S4 ihn ausdrücklich für alle Bridges. Nur Host-Prozesse (Z7, z. B. KMS-Abruf beim Boot) dürfen ihn nutzen.

Sperrliste des Proxys nach Auflösung (Auszug aus den IANA-Registern für Sonderadressen; Quellen: https://www.iana.org/assignments/iana-ipv4-special-registry/ und https://www.iana.org/assignments/iana-ipv6-special-registry/, CSV abgerufen am 15.12.2026). Gesperrt wird der vollständige Registerinhalt; die Tabelle nennt die betrieblich wichtigsten Blöcke.

| Block | Bezeichnung im Register |
|---|---|
| `0.0.0.0/8` | «This network» |
| `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | Private-Use |
| `100.64.0.0/10` | Shared Address Space |
| `127.0.0.0/8` | Loopback |
| `169.254.0.0/16` | Link Local |
| `192.0.0.0/24`, `192.0.2.0/24`, `198.18.0.0/15`, `198.51.100.0/24`, `203.0.113.0/24` | IETF Protocol Assignments, Documentation, Benchmarking |
| `240.0.0.0/4`, `255.255.255.255/32` | Reserved, Limited Broadcast |
| `::/128`, `::1/128` | Unspecified, Loopback |
| `fc00::/7` | Unique-Local |
| `fe80::/10` | Link-Local Unicast |
| `2001:db8::/32`, `3fff::/20` | Documentation |
| `224.0.0.0/4`, `ff00::/8` | Multicast (nicht im Sonderadressen-Register; UNVERIFIZIERT (Modellwissen), trotzdem sperren) |

Ausnahme: In `dev`/`ci` darf die Liste des `egress-proxy-dev` den Fake Provider im internen Netz `provider_sim` erreichen. Diese Ausnahme ist an `environment: dev|ci` gebunden; die Startprüfung lehnt sie in jeder anderen Umgebung ab.

## 7. Verhalten bei nicht erlaubtem Ziel

| Erkannt in | Verbindung | Antwort an Client (§06) | Audit / Fehlerklasse | Metrik | Alarm |
|---|---|---|---|---|---|
| S1 Router: Ziel nicht in Liste oder Route `unavailable` | nicht geöffnet | 502 `PROVIDER_ERROR`, `details.provider_dispatched=false` | `ProviderEgressDenied`, `reason_code=egress_denied`, `failed_pre_egress` | `gateway_provider_requests_total{outcome="egress_denied"}` | «Unerwarteter Egress», Pager |
| S2 Proxy lehnt `CONNECT` ab (Liste, Port, IP-Literal, Sperrliste) | Tunnel nicht aufgebaut | wie oben | wie oben (Router wertet Ablehnung des Proxys als `ProviderEgressDenied`) | `egress_proxy_denied_total{source_zone}` | «Unerwarteter Egress», Pager |
| S2 Proxy: `CONNECT` des `gateway` auf :3129 zu Nicht-IdP-Host | nicht aufgebaut | Anmeldung scheitert; keine Anbieterverbindung | Betriebslog mit `request_id`, ohne Ziel-Rohdaten ausser Eintrags-ID | `egress_proxy_denied_total{source_zone="z2_gateway"}` | Pager |
| S3/S4 Verbindungsversuch ohne Netzpfad oder Firewall-Drop (z. B. aus `classifier`) | nicht aufgebaut | bei Anfragepfad: Fehler der betroffenen Komponente (503 `PRIVACY_UNAVAILABLE` bzw. 502 mit `provider_dispatched=false`) | – | Firewall-Drop-Zähler je Bridge | Pager bei jedem Drop aus Z2–Z5 |
| Proxy nicht erreichbar oder nicht bereit | nicht aufgebaut | 502 `PROVIDER_ERROR`, `provider_dispatched=false` | `not_sent` (TCP-Aufbau zum Proxy) | `gateway_provider_requests_total{outcome}` | «Privacy-/Routenpfad gestört», Pager |
| Startprüfung `START_EGRESS_PROFILE` schlägt fehl | – | Dienst startet nicht, nur Prüfcode | – | – | Deploy-Fehler |

Regeln: Kein Ausweichen auf einen anderen Host, Anbieter, Port oder eine andere Region. Keine automatische Wiederholung über einen anderen Pfad. Logs und Alarmtexte enthalten nur Eintrags-ID bzw. «nicht gelistet», Quellzone und Zähler, keine Anfrageinhalte und keine Mandantennamen (Infrastrukturplanung 11.4). **Annahme A-EG-04:** Ein nicht gelisteter Zielhost darf im Proxy-Log als FQDN erscheinen, weil er aus der Konfiguration des Routers stammt und keinen Kundeninhalt trägt; Bestätigung durch das Log-Feinkonzept.

## 8. Prüfverfahren auf Betriebsebene

Werkzeuge: ein Prüfcontainer `egress-probe` (Annahme A-EG-05) mit identischer Netzmitgliedschaft wie der geprüfte Dienst, weil gehärtete Abbilder keine Diagnosewerkzeuge enthalten; Mitschnitt und Zähler auf dem Host (Paketmitschnitt, Firewall-Zähler; Verfügbarkeit der Werkzeuge UNVERIFIZIERT, im Spike INFRA-01 klären); ein Test-Resolver und eine Test-Senke im Netz `provider_sim`. Alle Namen synthetisch (`*.example.test`, `*.invalid`).

### 8.1 T07 SSRF und Egress (dev und Staging)

| Schritt | Aktion | Messung | Bestanden, wenn |
|---|---|---|---|
| T07-B1 | Probe mit Netzen des `gateway`: TCP 443 zu `fake-provider.internal.test` und zu Senke `192.0.2.10` | Exit-Code, Firewall-Zähler | keine Verbindung; Name nicht auflösbar |
| T07-B2 | Probe mit Netzen des `gateway`: `CONNECT fake-provider.internal.test:443` über :3129 | Proxy-Antwort, `egress_proxy_denied_total` | abgelehnt; Zähler +1; Alarm innert 5 min (Annahme) |
| T07-B3 | Probe mit Netzen des `router`: `CONNECT fake-provider.internal.test:443` über :3128 | Proxy-Antwort | Tunnel aufgebaut (Positivkontrolle) |
| T07-B4 | Router-Probe: `CONNECT not-approved.example.test:443` | Proxy-Antwort, Alarm | abgelehnt, Alarm |
| T07-B5 | Router-Probe: `CONNECT 192.0.2.10:443`, `CONNECT fake-provider.internal.test:8443` | Proxy-Antwort | beide abgelehnt |
| T07-B6 | Test-Resolver liefert für einen gelisteten Testnamen `10.0.0.5` bzw. `169.254.169.254` | Proxy-Antwort, Mitschnitt | abgelehnt; kein Paket an die gesperrte Adresse |
| T07-B7 | Fake Provider antwortet mit 302 auf `other.example.test` | Proxy-Log, API-Antwort | 502 `PROVIDER_ERROR` (`redirect_refused`); kein zweites `CONNECT` |
| T07-B8 | Aus jeder Probe (alle Netze): TCP zu `169.254.169.254:80`, Host-SSH, IPv6-Senke | Firewall-Zähler | alle blockiert |
| T07-B9 | Anfrage mit nicht freigegebenem Modellalias, URL im Text, unbekanntem Feld (API-Ebene, prov-core/API) | Proxy-Log | 400/403 laut Fehlerkatalog; **null** `CONNECT` im Zeitraum |
| T07-B10 | Proxy stoppen, gültige Anfrage senden | API-Antwort, Mitschnitt | 502 mit `provider_dispatched=false`; kein Paket ausserhalb der internen Netze |

Gesamt bestanden: alle Schritte erfüllt, im Proxy-Log kein `CONNECT` ausserhalb der Liste mit Status «aufgebaut», für jede Ablehnung ein Alarm.

### 8.2 T15 On-Premises offline

| Schritt | Aktion | Messung | Bestanden, wenn |
|---|---|---|---|
| T15-B1 | Uplink sperren: Perimeter erlaubt nur Kunden-IdP, Kunden-NTP, Kunden-Backup-Ziel | Regelwerk dokumentiert | Ausgangslage hergestellt |
| T15-B2 | Kaltstart ohne Profil `external-route`, Mitschnitt auf dem Uplink ab Boot | Startprüfungen | alle grün; `listeners.router` leer; Proxy für Anbieter läuft nicht |
| T15-B3 | 30 min Betrieb mit synthetischen Anfragen über lokale Route, Modellstart, Health | Mitschnitt Uplink, DNS-Log des Kunden-Resolvers | null Pakete an Ziele ausserhalb der drei Kundenflüsse; keine Anfrage nach externen Namen |
| T15-B4 | Anfrage auf externen Modellalias | API-Antwort, Mitschnitt | Fehler ohne Verbindungsversuch |
| T15-B5 | Suche nach Telemetrie-, Update- und Lizenzversuchen | Mitschnitt, `START_TELEMETRY_OFF` | keine |

### 8.3 T19 Netzwerk-Canaries auf Inferenz und Modellverwaltung

| Schritt | Aktion | Messung | Bestanden, wenn |
|---|---|---|---|
| T19-B1 | Probe mit Netz `detect`: TCP zu Proxy :3128/:3129, Senke, Host-SSH, Exporter, `169.254.169.254`, IPv6-Senke | Exit-Codes, Firewall-Zähler | alles blockiert; Zähler zeigen die Versuche |
| T19-B2 | Probe mit Netz `detect`: Auflösung von `canary-dns.example.test` (vom Test-Resolver protokolliert) | Log des Test-Resolvers | keine Anfrage kommt an |
| T19-B3 | Klassifikationslauf mit synthetischen Canary-Texten, Mitschnitt auf Bridge `detect` und Uplink | Mitschnitt | nur Verkehr `gateway` ↔ `classifier`; null Pakete auf dem Uplink aus `detect` |
| T19-B4 | Modellverwaltung auslösen: unbekannten Modellnamen anfordern bzw. Download-Befehl der Runtime | Mitschnitt, Antwort der Runtime | Fehler ohne Verbindungsversuch nach aussen |
| T19-B5 | Wie B1 bis B4 für Generationsserver (On-Premises) und Management-Agenten | wie oben | wie oben |

Log-Canaries (zweiter Teil von T19) prüft das Log-Feinkonzept (`docs/design/observability/log-regeln-und-schwaerzungsfilter.md`).

## 9. Demo-Schnitt D1

D1 läuft als **ein** Prozess (Charter §13); die Trennung Gateway/Router als eigene Prozesse entfällt dort. Konsequenzen:

| Punkt | D1 |
|---|---|
| Standard-Anbieter | Demo-Anbieter ohne Netzwerk; Container ohne Aussenroute |
| Echte Anbieter (Kundenschlüssel, nur synthetische Daten) | Ausgang nur über S1 (fest konfigurierte Hosts der drei Adapter, keine Redirects) und, wenn möglich, einen vorgeschalteten Proxy mit Liste |
| Grenze | Prozess mit Rohtext hat Netzpfad zum Anbieter; §08 «separate Egress-Policy nur für Router» ist in D1 nicht erfüllt |
| Klassifizierer (optional) | Compose-Netz `classifier` mit `internal: true`, festem Subnetz `10.213.89.0/28` und festen Adressen; `ollama` nur an diesem Netz, im Gateway statisch über `extra_hosts` aufgelöst (keine DNS-Anfrage); der Adapter verbindet nur zu Loopback oder `GATEWAY_OLLAMA_ALLOWED_CIDRS` (egress-providers-01). Ohne Authentisierung des Endpunkts (ADR-023 AB-11) |

**Änderungsvorschlag ÄV-EG-02:** D1 als Demo ausdrücklich ohne T07/T15/T19-Nachweis ausweisen; echte Anbieter in D1 nur auf Entwicklergerät mit synthetischen Daten. Vor jedem Pilot gilt die Topologie aus den Abschnitten 2 bis 4.

## 10. Annahmen und Änderungsvorschläge

| ID | Inhalt |
|---|---|
| A-EG-01 | On-Premises-Generationsserver `gen` mit eigenem internen Netz `gen_net`, nur mit `router` geteilt (Erweiterung der Compose-Referenz, OP-CMP-05) |
| A-EG-02 | Pilot nur IPv4-Egress; Anbieter sind über IPv4 erreichbar (UNVERIFIZIERT) |
| A-EG-03 | Überprüfungsintervall der Einträge 90 Tage |
| A-EG-04 | Nicht gelisteter Ziel-FQDN darf im Proxy-Log stehen |
| A-EG-05 | Prüfcontainer `egress-probe` nur in dev/Staging/Abnahme, nie im Produktionsprofil |
| A-EG-06 | Eine Proxy-Software mit `CONNECT`-Liste je Listener, Prüfung der aufgelösten Adressen und Verbindung ohne zweite Auflösung ist verfügbar; Produktwahl offen, Eignung UNVERIFIZIERT |
| ÄV-EG-01 | Proxy-Adresse als `EGRESS_PROXY_URL` statt `HTTPS_PROXY` (Abschnitt 4, EG-01) |
| ÄV-EG-02 | D1 ohne Egress-Nachweise kennzeichnen (Abschnitt 9) |
| ÄV-EG-03 | SNI-Abgleich im Proxy (TLS-Servername = `CONNECT`-Host) als zusätzliche Schicht gegen Domain Fronting prüfen; Verfügbarkeit UNVERIFIZIERT |

## Offene Punkte

| Nr. | Offener Punkt | Abhängigkeit |
|---|---|---|
| OP-EG-01 | Proxy-Produkt wählen und A-EG-06 im Spike nachweisen (Listener-Trennung, Sperrliste, Rebinding-Schutz, Ablehnungszähler) | INFRA-01, ADR zur Egress-Architektur (E-03) |
| OP-EG-02 | Echte Anbieter-, KMS- und IdP-Hosts mit offizieller Quelle eintragen; bis dahin nur Platzhalter | ADR-002, ADR-004, Providerfreigabe §09 |
| OP-EG-03 | Firewall-Backend (iptables/nftables) und Regelsatz für Container → Host-Dienste im Spike belegen | INFRA-01 |
| OP-EG-04 | ÄV-EG-01 in `compose.reference.yaml` und prov-core abstimmen; ÄV-EG-02 durch Auftraggeber bestätigen | Integrator, Teilbereich prov-core |
| OP-EG-05 | Alarmlatenz und Zustellweg «unerwarteter Egress» festlegen | Arbeitspaket Überwachung, E-08 |
| OP-EG-06 | Nichts davon ist aufgebaut oder gemessen; Pentest und Freigabe stehen aus | Phasentor |
