# ADR-008: Offline- und On-Premises-Bereitstellung (Variante B)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 P05/P09, §02 «Trust Boundaries» und «ADRs (vor Build)», §03 «Detector-Port», §04 «Supply Chain» und «Rollen und Rechte», §08 «Varianten», «Local AI Deployment», «Baseline», «CI/CD», «Release Gate», §10 T15, T16, T19, T20 und «Release Gates»; Charter §13 (Demo D1); ADR-001, ADR-002, ADR-005, ADR-006, ADR-007 (in Arbeit)

## Status

| Feld | Wert |
|---|---|
| Status | Vorgeschlagen - Entscheid des Inhabers ausstehend |
| Datum des Entscheids | offen |
| Ticket | ARCH-01; Umsetzung INFRA-05, INFRA-13, LAI-08, LAI-09, OPS-01 |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-001 (Image, Profile), ADR-002 (IdP), ADR-003 (Runtime, Modell), ADR-004 (Variante A), ADR-005 (Datenbank), ADR-006 (Audit-Export), ADR-007 (Geheimnisse, Signaturschlüssel) |

Begründung des Status: Die technischen Regeln dieses ADR (Abschnitt «Entscheid», Regeln OPS-OFF-01 bis OPS-OFF-14) leiten sich aus den Sicherheitsinvarianten ab und gelten für das Team als gesetzt. Drei Punkte betreffen aber die Kundenvariante selbst und damit Vertrag, Angebot und Haftung: ob Variante B im ersten Pilot angeboten wird, wer sie betreibt (E-10) und wie Lizenz und Support ohne Rückkanal geregelt werden. Diese Entscheide liegen beim Owner LeLu KLG. Das weicht vom ADR-Index ab (Widerspruch W1).

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | DevOps/Platform Engineer (Index), Verfasser in der Rolle Chefarchitekt |
| Beteiligte Fachrollen | Security Engineer, Supply-Chain/Lizenz-Analyst, Local-AI/ML Engineer, Datenbank-Architekt, QA/Test Engineer |
| Annahme durch | technische Regeln: Chefarchitekt/PO am Phasentor; Kundenvariante, Betriebsmodell, Lizenz- und Supportmodell: Owner LeLu KLG |

## Kontext

Master v0.2 §08 «Varianten» beschreibt Variante B als «isolierte Instanz, kundeneigener IdP/Secrets, lokaler Inferenzserver; offline-tauglich ohne Lizenz-Heartbeat/Telemetry». §01 P09 macht sie zu einer Must-Anforderung mit dem Wort «optional». §08 «Local AI Deployment» verlangt ein lokal bereitgestelltes Modell mit dokumentierter Lizenz und Digest. §03 «Detector-Port» verbietet einen automatischen Modelldownload und einen externen Fallback zur Laufzeit. Das Release Gate verlangt für On-Prem zusätzlich einen Offline-Installations- und Upgrade-Test und eine SBOM für den Kunden. §08 «Baseline» sagt: «Kubernetes erst bei Bedarf, nicht MVP-Voraussetzung».

Vorarbeiten: `docs/infrastructure/infrastrukturplanung.md` (Abschnitt 3.3 Topologie, Abschnitt 6 Plattformempfehlung P1 Compose, Abschnitt 8.2 Offline-Prüfung von Signaturen, Abschnitt 15 Bundle, E-10), `docs/design/platform/ops/bereitstellungsvarianten.md` (Variante `onprem`, Startprüfungen 7.1, Release-Gate-Abweichungen Abschnitt 8) und `docs/architecture/lokale-ki-architektur.md` (Runtime-Empfehlung, Modell-Pinning, Härtung). Dieses ADR fällt den dort offen gelassenen Entscheid zur Auslieferungsform und bündelt die Offline-Regeln.

Messwerte: `docs/architecture/spike-lokale-ki-ergebnisse.md` liegt bei Abfassung nicht vor. Alle Angaben zu Hardware, Latenz, VRAM und Durchsatz sind deshalb **Messwerte ausstehend**. Die Kompatibilitätsmatrix (Betriebssystem, Container-Runtime, GPU, Treiber) fehlt ebenfalls (`bereitstellungsvarianten.md` OP-06).

Randbedingungen:

1. Die Release-Planung sieht für den ersten Pilot Variante A vor (`docs/backlog/release-plan.md` OP-05). Variante B ist Zielbild, nicht Teil von D1.
2. **Annahme:** Das Gateway-Image ist dasselbe für alle Varianten (ADR-001 Treiber 5, `bereitstellungsvarianten.md` R-05).
3. **Annahme:** Der Kunde stellt einen Host mit GPU bereit, solange kein GPU-freier Klassifizierer im Benchmark besteht (`bereitstellungsvarianten.md` X-02).

## Entscheidungstreiber

1. Offline-Invarianten technisch erzwungen, nicht nur konfiguriert: kein externer Egress, keine Telemetrie, kein Lizenz-Heartbeat, kein Laufzeit-Modelldownload (§08, §03).
2. Lieferkette offline prüfbar: signierte Artefakte, gepinnte Digests, SBOM, Vertrauensanker ausserhalb des Bundles (§04 Supply Chain).
3. Eine getestete Topologie für alle Varianten; kleiner Testumfang für T08, T15, T19.
4. Betreibbar durch die IT eines KMU ohne Kubernetes-Kenntnisse; Support ohne Fernzugriff.
5. Verträglich mit ADR-005, ADR-006, ADR-007 ohne Cloud-Dienst.
6. Aufwand für ein kleines Team (Build, Kompatibilitätsmatrix, Versionspflege), qualitativ.
7. Umkehrbarkeit: späterer Wechsel auf Kubernetes oder Appliance ohne Codeänderung.

## Optionen

### Option A: Docker-Compose-Bundle (signierte OCI-Images per Digest, `gatewayctl`)

Ein versioniertes Bundle je Release: Container-Images als OCI-Archive, Compose-Dateien mit `image: …@sha256:<digest>`, Konfigurationsvorlagen, Migrationen, Werkzeug `gatewayctl` (Arbeitstitel) für Prüfung, Vorprüfung, Installation, Upgrade, Rückfall und Diagnosepaket. Modell-Artefakte als getrenntes Bundle mit Manifest. Läuft auf einem Kunden-Host mit Docker Engine und Compose-Plugin unter systemd (Topologie T-1). Entspricht Plattformempfehlung P1 der Infrastrukturplanung. Untervariante A2: gleiche Artefakte mit Podman/Quadlet für Kunden mit Podman-Vorgabe (Infrastrukturplanung P2, Prüfung im Spike INFRA-01).

### Option B: Kubernetes mit Helm-Chart

Ein Helm-Chart mit denselben Images, Auslieferung der Images in eine kundeneigene, vom Internet getrennte Registry. Netzwerkisolation über NetworkPolicies, GPU über einen Geräte-Plugin des Clusters. Setzt beim Kunden einen betriebenen Cluster voraus (Infrastrukturplanung P3/P4).

### Option C: VM-Appliance

LeLu liefert ein fertiges VM-Image mit gehärtetem Betriebssystem, Container-Runtime, Images und Modell. Der Kunde importiert es in seinen Hypervisor und reicht die GPU durch. Updates kommen als neues Image oder als Bundle in die Appliance.

### Option D: Reiner Paket- oder Python-Install

Installation als Python-Wheels bzw. Betriebssystempakete direkt auf dem Host, Dienste als systemd-Units, PostgreSQL und Inferenz-Runtime aus der Paketquelle des Kunden oder separat installiert.

## Trade-offs

| Kriterium | A Compose-Bundle | B Kubernetes/Helm | C VM-Appliance | D Paket/Python |
|---|---|---|---|---|
| Egress-Isolation | interne Container-Netze, Egress-Proxy nur im Profil `external-route`, Host-Firewall; in T15/T19 prüfbar | NetworkPolicies, wirksam nur mit passendem CNI des Kunden (UNVERIFIZIERT (Modellwissen) je Cluster) | wie A innerhalb der VM, zusätzlich Hypervisor-Netz | nur Host-Firewall; Gateway und Inferenz teilen Host-Netz und Benutzerkontext |
| Lieferkette (Digest, Signatur, SBOM) | Digests in Compose, Offline-Prüfung durch `gatewayctl`, SBOM je Image | gleich gut, zusätzlich Registry-Spiegel beim Kunden | Image-Signatur plus Inhalt; SBOM muss auch das Betriebssystem abdecken | Wheels mit Hashes möglich; Systembibliotheken, Runtime und PostgreSQL ausserhalb der SBOM |
| Härtung §08 Baseline | non-root, read-only, Capabilities aus, Limits je Container (Infrastrukturplanung 5.1) | gleich, über Pod-Security | wie A, Härtung des OS durch LeLu | nur über systemd-Optionen; Prozessisolation schwach |
| Topologie-Parität mit SaaS und CI | hoch: eine Compose-Topologie (R-05) | tief: zweite Manifestwelt neben Compose | hoch innerhalb der VM, aber zusätzliches OS-Artefakt | keine: andere Struktur als jede andere Umgebung |
| Anforderung an den Kunden | Linux-Host, Docker oder Podman, GPU-Treiber, Grundkenntnisse | betriebener Cluster, GPU-Plugin, Registry | Hypervisor mit GPU-Durchreichung | Linux-Kenntnisse, Python, PostgreSQL-Betrieb |
| Verantwortung OS-Patches | Kunde (E-10 a) | Kunde | LeLu über Appliance-Updates; widerspricht E-10 a | Kunde |
| Testaufwand LeLu | ein Referenzaufbau je Matrixzeile | zusätzlich Cluster-Varianten | Hypervisor-Varianten und OS-Updates | je Distribution eigene Pakete |
| Eignung MVP | ja | nein (§08 Baseline) | später, bei Bedarf | nein |
| Umkehrbarkeit | hoch: Images bleiben gleich, Chart oder Appliance später möglich | hoch | mittel | tief |

Kosten nur qualitativ; Zahlen im internen Dokument (nicht im Repo).

- **A** nutzt Artefakte und Tests, die für Variante A ohnehin entstehen. Schwäche: Die Container-Runtime des Kunden kann Firewall-Regeln beeinflussen (Infrastrukturplanung 5.3); deshalb prüft `gatewayctl` die Regeln vor dem Start.
- **B** ist ehrlich gut für Kunden mit Cluster, verdoppelt aber die Topologiedefinition und verlangt Fähigkeiten, die ein KMU selten hat. Nicht verworfen, nur nicht MVP.
- **C** senkt die Hürde für Kunden ohne Betriebspersonal (X-01), macht LeLu aber zum Betreiber des Betriebssystems ohne Zugang zur Maschine. Sicherheitsupdates des OS hingen dann an LeLu-Releases.
- **D** ist am leichtesten zu bauen und am schwersten nachzuweisen: kein gepinnter Gesamtstand, keine Container-Härtung, keine getrennte Vertrauenszone für den Klassifizierer (§02 Trust Boundaries). Verworfen.

## Entscheid

**Empfehlung (technischer Teil vom Team angenommen, Kundenvariante beim Inhaber):** Option A, Compose-Bundle mit signierten OCI-Images und gepinnten Digests, als einzige unterstützte Auslieferung der Variante B im MVP. A2 (Podman/Quadlet) wird im Spike INFRA-01 geprüft und erst nach bestandenem T15 unterstützt. B und C bleiben Ausbauoptionen auf Kundenbedarf; D ist verworfen. Kubernetes ist keine Voraussetzung für Variante B.

### Offline-Regeln (verbindlich für Variante B)

| Nr. | Regel | Umsetzung | Nachweis |
|---|---|---|---|
| OPS-OFF-01 | Kein externer Egress im Standard | Anbieter-Allowlist (E1) leer, Egress-Proxy startet nur mit Profil `external-route` (R-03: drei Schritte des Kunden); Inferenz-, DB- und Zählernetz ohne Ausgang; erlaubt nur Kunden-IdP, Kunden-NTP, Sicherungsziel im Kundennetz | T15, T19, Startprüfung `START_EGRESS_PROFILE` |
| OPS-OFF-02 | Keine Telemetrie, kein Lizenz-Heartbeat, keine Update-Suche | keine solchen Endpunkte im Code und in der Konfiguration; Runtime-Schalter laut `lokale-ki-architektur.md` Abschnitt 12 (llama.cpp `--offline`, Ollama `OLLAMA_NO_CLOUD=1` nur in Entwicklung); keine Lizenzprüfung in der Software (offener Punkt 3) | `START_TELEMETRY_OFF`, Netz-Canary T19 |
| OPS-OFF-03 | Kein Modelldownload zur Laufzeit | Modell-Volume read-only, kein Schreibpfad und kein Ausgang im Inferenzcontainer; kein Download-Parameter der Runtime (bei llama.cpp `-hf` unzulässig); Gateway ruft keine Pull-Schnittstelle auf | `START_MODEL_DIGEST`, T19, Code-Review |
| OPS-OFF-04 | Modell mit Lizenz und Digest | getrenntes Modell-Bundle mit Manifest (Name, Quelle, Revision, SHA-256, Lizenz, Freigabevermerk; Infrastrukturplanung 15, `models.lock` gemäss `tech-stack-und-lizenzen.md` GAP-STK-08); Lizenztext und Model Card im Bundle; Modellwahl nach ADR-003 | Readiness-Fehler `ModelPinMismatch` bei Abweichung, T20 |
| OPS-OFF-05 | Signierte Images mit gepinnten Digests | Compose referenziert nur `@sha256`; `gatewayctl` prüft signierte Prüfsummendatei und Image-Signaturen offline gegen einen Vertrauensanker, der auf getrenntem Weg übergeben und nie dem Bundle entnommen wird | Negativtest: verändertes Bundle und fremder Anker werden abgelehnt |
| OPS-OFF-06 | SBOM für Kunden | CycloneDX je Image und Modell-Bundle, Gesamt-SBOM, `THIRD_PARTY_NOTICES`, Scan-Ergebnis zum Bundle-Stand | Release Gate RG-12 |
| OPS-OFF-07 | Offline-Installation und -Upgrade als Release-Gate | Workflow `onprem-bundle.yml`: Installation ohne Aussenroute, Upgrade vom Vorgänger-Release, Rückfall auf vorherige Digests | RG-11, T15 |
| OPS-OFF-08 | Kundeneigener IdP | Gateway ist OIDC-Client des Kunden-IdP im Kundennetz (ADR-002 Punkt 5); kein IdP von LeLu im MVP-Bundle (Widerspruch W4) | T06 und T15 mit Kunden-IdP im Referenzaufbau |
| OPS-OFF-09 | Kundeneigener Secret Store ohne Cloud-KMS | lokale Envelope-Verschlüsselung K3, Hauptschlüssel in Verwahrung des Kunden (Infrastrukturplanung 9.2); Details ADR-007 | `START_SECRET_BACKEND=local-envelope`, Rotationsübung RG-07 |
| OPS-OFF-10 | Datenbank und Audit ohne externen Dienst | PostgreSQL-Container aus dem Bundle mit RLS und Rollen nach ADR-005; Audit-Checkpoints und Export nach ADR-006 (Entscheid A + C) in Speicher des Kunden (Festlegung 6) | T05, T12, T14 im Referenzaufbau |
| OPS-OFF-11 | Updates nur per Offline-Bundle | `gatewayctl` prüft Upgrade-Pfad, erzwingt Backup, Expand-Migration, Smoke, Rückfall; Sprung über nicht unterstützte Versionen wird verweigert | RB-14, RG-09 |
| OPS-OFF-12 | Support ohne Fernzugriff | Diagnosepaket mit Allowlist (Versionen, Digests, Health, Prüfcodes, Metrik-Schnappschuss), das der Kunde vor Weitergabe einsieht; keine Logs mit Inhalt, keine Konfigurationswerte mit Geheimnissen | Canary-Suche im Diagnosepaket (T08) |
| OPS-OFF-13 | Startprüfungen blockieren statt warnen | Prüfcodes aus `bereitstellungsvarianten.md` 7.1 (u. a. `START_TENANT_COUNT`, `START_SWAP_COREDUMP`, `START_DETECTOR_LOCAL`); Fehlschlag verhindert den Start | Test je Prüfcode |
| OPS-OFF-14 | Fail closed ohne Ausweichroute | fällt Klassifizierer, Datenbank oder Geheimnisspeicher aus, wird blockiert; keine Umschaltung auf Cloud-Klassifizierer oder externen Anbieter (R-01) | T03, T16 |

### Weitere Festlegungen

1. **Profil:** On-Prem startet standardmässig im Profil `split` (ADR-001), damit dieselbe Prozess- und Rollentrennung wie im SaaS-Pilot gilt und nur eine Topologie getestet wird. `all-in-one` ist auf Wunsch des Kunden zulässig, verlangt aber einen eigenen T15-Lauf und die dokumentierte Annahme von RISK-DATA-07 (Widerspruch W6).
2. **Runtime:** Zielruntime ist die in ADR-003 gewählte; Empfehlung laut `lokale-ki-architektur.md` E3 ist `llama-server`, gepinnt per Image- und GGUF-Digest, Prompt-Cache aus. Ollama ist nicht Teil des Bundles.
3. **Zähler:** Valkey bleibt im MVP-Bundle (Infrastrukturplanung 15); eine Variante ohne Zusatzdienst (Charter H6) wird nach dem Pilot bewertet.
4. **Release Gate zweigeteilt (Änderungsvorschlag AV-OPS-03, Entscheid am Phasentor):** «Produktfreigabe durch LeLu» (Referenzaufbau, Bundle, T15, SBOM) und «Inbetriebnahme durch den Kunden» (Abnahmeprotokoll mit Restore, Rotation, Kontakten). §08 «Release Gate» nennt diese Teilung nicht; bis zur Annahme gelten alle Gate-Punkte ungeteilt.
5. **Hardware:** Messwerte ausstehend. Keine Dimensionierungszusage an Kunden, bevor Messungen auf dokumentierter Referenzhardware vorliegen (§08 «Initiale technische Ziele»).
6. **Audit-Export (ADR-006 offener Punkt 2, dort an ADR-008 verwiesen):** Der Kunde stellt einen vom Gateway-Host getrennten Speicher mit eigener Administration bereit, auf den das Gateway nur schreibt (ADR-006 Variante b). Fehlt ein solcher Speicher, geht die Exportkopie in die Sicherung des Kunden (Variante c); das Abnahmeprotokoll hält fest, dass dann nur Signatur und Kopie in einem anderen Verwaltungsbereich schützen. Ein Speicher ausserhalb des Kundennetzes ist ausgeschlossen.

### Verhältnis zum Demo D1

| Merkmal D1 (Charter §13) | Übernahme in Variante B | Begründung |
|---|---|---|
| Start mit einem Befehl (`docker compose up` oder Startskript) | ja, als Bedienkonzept; in B ruft `gatewayctl` Prüfung und Compose auf | gleicher Mechanismus, KMU-tauglich |
| Demo-Anbieter ohne Netzwerk | ja, als Smoke-Test nach Installation und Upgrade (synthetischer Text, kein Egress) | macht T15 ohne externen Dienst prüfbar |
| keine Telemetrie, keine externen Schriften oder Skripte (D1-01, Charter §12) | ja, unverändert | gleiche Invariante |
| Ollama-Adapter ohne Modelldownload (D1-06) | Grundsatz ja, Runtime nein | B nutzt die ADR-003-Runtime hinter demselben Detector-Port |
| ein Prozess, Build aus Quellcode | nein | B verlangt signierte Images per Digest und Profil `split` |
| SQLite | nein | B nutzt PostgreSQL mit RLS (ADR-005) |
| lokaler Demo-Administrator mit Passwort | nein | B nutzt den Kunden-IdP (ADR-002, §02) |
| Prozess mit Rohtext hat Netzpfad zum Anbieter | nein | B trennt Router und Egress-Proxy (`netzwerkgrenzen-und-egress.md` ÄV-EG-02) |

Ergebnis: D1 ist Keimzelle des Bedienkonzepts und des Offline-Smoke-Tests, nicht des Auslieferungsartefakts. D1 erbringt keinen T15- oder T19-Nachweis und darf nicht als Offline-Variante bezeichnet werden. Empfehlung für D1 ohne Mehraufwand: einmal mit getrenntem Netz starten und «Ausprobieren» mit dem Demo-Anbieter durchspielen; das Ergebnis wird im Demo-Protokoll vermerkt, nicht als T15.

## Validierung

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| T15 im netzisolierten Lauf | Installation, Upgrade vom Vorgänger, Rückfall gelingen; Firewall-Zähler zeigt keinen Verbindungsversuch nach aussen; lokale Route antwortet | DevOps/Platform Engineer | INFRA-13 | offen |
| T19 Netz- und Log-Canaries | kein Egress und keine persistierten Rohtexte auf Inferenzserver, Containern, Modellverwaltung, Observability | Security Engineer | LAI-08, INFRA-07 | offen |
| Signaturprüfung offline | verändertes Image, veränderte Prüfsummendatei und fremder Anker führen zum Abbruch vor dem Laden | Supply-Chain/Lizenz-Analyst | INFRA-05 | offen |
| Modell-Pin | abweichender Digest → Dienst nicht bereit, keine Anfrage an Anbieter (T16) | Local-AI/ML Engineer | LAI-09 | offen |
| SBOM-Vollständigkeit | SBOM aus Lockfile und aus Image stimmen überein; Modell-Bundle enthalten | Supply-Chain/Lizenz-Analyst | INFRA-13 | offen |
| Startprüfungen | jeder Prüfcode aus 7.1 blockiert bei Verstoss | QA/Test Engineer | OPS-01 | offen |
| Kunden-IdP offline | Login über OIDC im Referenzaufbau ohne Internet (ADR-002 Validierung) | Security Engineer | IAM-01 | offen |
| Hardware und Latenz | Messung auf Referenzhardware, Eintrag in Kompatibilitätsmatrix | Performance/Capacity Engineer | LAI-Spike | Messwerte ausstehend |

Widerlegt wird der Entscheid, wenn T15 mit Compose auf den Referenz-Betriebssystemen nicht stabil erreichbar ist, wenn die Container-Runtime die Egress-Regeln nicht verlässlich einhält oder wenn mehrere Pilotkunden ausschliesslich Kubernetes zulassen. Dann Neubeurteilung von B.

## Konsequenzen

**Positiv:** Ein Image-Satz und eine Topologie für SaaS und On-Prem; Offline-Invarianten sind Startprüfungen und Release-Gates statt Konfigurationsempfehlungen; der Kunde kann jede Lieferung ohne LeLu-Zugang prüfen.

**Negativ und Restrisiken:** LeLu sieht nicht, welche Version ein Kunde betreibt; Sicherheitskorrekturen wirken erst nach Einspielen durch den Kunden (RISK-INF-09 heterogene Umgebungen). Bei kompromittiertem Kunden-Host schützt keine Softwaremassnahme (§02). RLS schützt nicht gegen den Datenbank-Admin des Kunden (ADR-005). VRAM und RAM werden nicht genullt (`lokale-ki-architektur.md` Abschnitt 12, Restrisiko).

**Folgearbeiten:** `gatewayctl` mit Prüfung, Vorprüfung, Upgrade, Rückfall, Diagnosepaket; Kompatibilitätsmatrix; Referenzaufbau mit GPU; Runbooks RB-05, RB-06, RB-14; Installationsleitfaden On-Prem.

**Auswirkungen auf Sicherheit und Datenschutz:** Keine neuen Datenflüsse. Der einzige Fluss von LeLu zum Kunden ist das Bundle; es gibt keinen Rückfluss. Das Diagnosepaket ist ein neuer, vom Kunden ausgelöster Ausgang mit Allowlist und muss im Threat Model geführt werden. Eine externe Route bleibt eine bewusste Freigabe des Kunden; ein Schweizer oder lokaler Gateway-Standort heisst nicht lokale Modellverarbeitung bei externer Route (R-02).

### Kosten- und Betriebsfolgen (qualitativ, keine Preise)

| Bereich | LeLu | Kunde |
|---|---|---|
| Update-Prozess | Bundle je Release bauen, signieren, offline testen; Versionshinweise mit Sicherheitseinstufung; unterstützter Upgrade-Pfad und Unterstützungsdauer älterer Versionen | Bundle übertragen, prüfen, im Wartungsfenster einspielen; Backup vorher |
| Modellwechsel | Benchmark, Freigabe, separates Modell-Bundle (T20) | Einspielen wie Release; Rückfall auf vorheriges Modell |
| Support ohne Fernzugriff | Diagnose aus Diagnosepaket und Prüfcodes; längere Durchlaufzeiten als bei SaaS; Referenzaufbau zum Nachstellen | Personal für OS, GPU-Treiber, Netz, Sicherung, Überwachung (X-01) |
| Testinfrastruktur | Referenzaufbau mit GPU je Matrixzeile, netzisolierter CI-Lauf | Restore- und Rotationsübung bei Inbetriebnahme |
| Bundle-Grösse | Modell-Artefakte im Bereich mehrerer Gigabyte (Dateigrössen der Kandidaten in `lokale-ki-architektur.md` 4.1) | Übertragungsweg und Speicher für mindestens zwei Releases (Rückfall) |

### Verträglichkeit mit anderen ADR

| ADR | Verträglichkeit |
|---|---|
| ADR-001 | verträglich: ein Image, Profile `split` und `all-in-one`; Standard für On-Prem hier `split` (W6) |
| ADR-002 | verträglich für Kunden mit OIDC-IdP; offen für Kunden ohne IdP (W4) |
| ADR-003 | abhängig: Runtime und Modell aus ADR-003; dieses ADR verlangt nur Pinning, Lizenz, Offline-Schalter |
| ADR-005 | verträglich: PostgreSQL-Container aus dem Bundle, identischer Rollen-Bootstrap durch den Installer, RLS auch bei einem Mandanten aktiv; kein externer Dienst |
| ADR-006 | verträglich: Entscheid A + C ohne Cloud-Dienst; Signaturschlüssel lokal (ADR-007), Export in Speicher des Kunden gemäss Festlegung 6 (beantwortet ADR-006 offener Punkt 2 für On-Prem); Option D ist dort für offline bereits ausgeschlossen |
| ADR-007 | verträglich unter der Bedingung, dass ADR-007 K3 (lokale Envelope-Verschlüsselung) für On-Prem zulässt und den Signaturschlüssel für Audit-Checkpoints ohne Cloud-KMS abbildet; ADR-007 liegt bei Abfassung nicht vor |

### Widersprüche zu vorhandenen Dokumenten

| Nr. | Dokument | Widerspruch | Auflösung in diesem ADR |
|---|---|---|---|
| W1 | `docs/adr/README.md` | Index: ADR-008 braucht keinen Entscheid des Auftraggebers | Status «Vorgeschlagen», weil Kundenvariante, Betriebsmodell E-10 und Lizenzmodell Vertragsfragen sind; Index nachführen |
| W2 | `docs/architecture/tech-stack-und-lizenzen.md` Abschnitt 4.7 (Cosign) | «Verifikation nie mit übersprungenem Transparenz-Log» trifft auf Offline-Prüfung ohne Zugang zum Log | kein echter Widerspruch, wenn der Log-Nachweis offline geprüft statt übersprungen wird: Laut Sigstore-Doku lässt sich mit einem mitgelieferten Bundle prüfen, dass ein Eintrag im Transparenz-Log steht, ohne das Log abzufragen; der signierte Zeitstempel (SET) wird gegen den öffentlichen Schlüssel des Logs geprüft (Quelle 10, als experimentell gekennzeichnet). Dieser Schlüssel gehört zum getrennt übergebenen Anker (Infrastrukturplanung 8.2, [Q34]). Signaturmodell offen (offener Punkt 4); Nachweis mit der eingesetzten Cosign-Version in INFRA-05 |
| W3 | `docs/design/platform/ops/bereitstellungsvarianten.md` X-02 vs. `docs/architecture/lokale-ki-architektur.md` E1 (c) | X-02 schliesst On-Prem ohne GPU aus; lokale KI sieht NER-only als GPU-freie On-Prem-Variante vor | X-02 gilt, bis ein GPU-freier Kandidat im Benchmark besteht |
| W4 | `docs/adr/ADR-002-identitaetsprovider.md` Entscheid Punkt 5 | mitgelieferter OSS-IdP im Bundle für Kunden ohne IdP; Master v0.2 §08 B nennt «kundeneigener IdP» | nicht im MVP-Bundle; Kunden ohne IdP sind für Variante B im MVP nicht geeignet; Entscheid beim Inhaber (offener Punkt 5) |
| W5 | Charter §13 (D1-Klassifizierer über Ollama) vs. `lokale-ki-architektur.md` E3 | D1 nutzt Ollama, On-Prem-Ziel ist `llama-server` | kein Konflikt im Code dank Detector-Port; Ollama nicht im Bundle |
| W6 | `docs/adr/ADR-001-modularer-monolith.md` Festlegung 4 | `all-in-one` für kleine On-Prem-Installationen vorgesehen | Standard `split`; `all-in-one` nur mit eigenem T15-Lauf und dokumentierter Risikoannahme |

Kein Widerspruch zu `docs/infrastructure/infrastrukturplanung.md` Abschnitte 3.3 und 15 und zu `docs/design/platform/ops/netzwerkgrenzen-und-egress.md` Abschnitt 9: dieses ADR übernimmt deren Bundle-Inhalt und die Abgrenzung von D1.

## Quellen

1. Master-Spezifikation v0.2, Kapitel §01, §02, §03, §04, §08, §10 (verbindlich).
2. `docs/infrastructure/infrastrukturplanung.md`, Abschnitte 3.3, 5, 6, 8.2, 9.2, 14, 15, 19 (E-02, E-10); darin [Q34] GitHub Artifact Attestations und Offline-Prüfung, [Q36] Sigstore Cosign, abgerufen 14.12.2026.
3. `docs/design/platform/ops/bereitstellungsvarianten.md`, Abschnitte 3, 5, 6, 7, 8.
4. `docs/architecture/lokale-ki-architektur.md`, Abschnitte 4.1, 5, 12, 18 (E1, E3); darin [Q10] llama.cpp Server-README, abgerufen 14.12.2026.
5. `docs/architecture/tech-stack-und-lizenzen.md`, Abschnitte 4.7, 8.2, 8.3 und 10 (Syft, Cosign, CycloneDX, GAP-STK-08).
6. `docs/design/platform/ops/netzwerkgrenzen-und-egress.md` Abschnitt 9; `docs/design/platform/ops/compose-aufbau.md`.
7. `docs/backlog/release-plan.md` OP-05; `docs/backlog/release-d1-demo.md` D1-01, D1-06.
8. `docs/architecture/spike-lokale-ki-ergebnisse.md`: bei Abfassung nicht vorhanden, daher Messwerte ausstehend.
9. Aussagen zu Kubernetes-NetworkPolicies, Helm und VM-Appliances: UNVERIFIZIERT (Modellwissen), keine Versions- oder Funktionszusage.
10. Sigstore-Dokumentation, «Verifying Signatures», https://docs.sigstore.dev/cosign/verifying/verify/, abgerufen 15.12.2026 (Bundle-Annotation: Log-Eintrag prüfen «without hitting the log», SET gegen den öffentlichen Schlüssel des Logs; experimentell).
11. llama.cpp Server-README, https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/README.md, abgerufen 15.12.2026: `--offline` («prevents network access»), `-hf`/`--hf-repo` lädt aus einem Hugging-Face-Repository.

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Variante B im ersten Pilot anbieten | (a) nur Variante A im ersten Pilot; (b) A und B | (a); B erst nach bestandenem T15 und RG-11/RG-12 (`release-plan.md` OP-05) |
| 2 | Betriebsmodell Variante B (E-10) | (a) Kunde betreibt Host, LeLu liefert Bundle; (b) LeLu betreibt im Kundennetz | (a); (b) bräuchte Fernzugriff und widerspricht dem Offline-Grundsatz |
| 3 | Lizenzdurchsetzung ohne Heartbeat | (a) rein vertraglich, keine technische Prüfung; (b) offline signierte Lizenzdatei ohne Rückmeldung | (a) im MVP: keine zusätzliche Ausfallursache, denn eine abgelaufene oder beschädigte Lizenzdatei würde den Betrieb sperren; (b) später prüfen |
| 4 | Signaturmodell für Offline-Prüfung | (a) eigener Release-Schlüssel, öffentlicher Schlüssel getrennt übergeben; (b) schlüssellose Signatur mit offline mitgeliefertem Vertrauensanker | Entscheid im Spike INFRA-05 mit ADR-007; Kriterium: Prüfung ohne Netz und ohne Abschalten der Log-Prüfung |
| 5 | Kunden ohne eigenen IdP | (a) für Variante B im MVP nicht geeignet; (b) OSS-IdP im Bundle (ADR-002) | (a); (b) vergrössert Bundle, Patch- und Supportumfang |
| 6 | Supportdauer und Kanal für Sicherheitsmitteilungen | vertraglich festzulegen (`bereitstellungsvarianten.md` OP-08) | im Vertragsentwurf (privat) regeln |

Weitere offene Punkte ohne Inhaberentscheid: Kompatibilitätsmatrix (OP-06), Referenzhardware und Messwerte (ausstehend), Prüfung von A2 Podman (INFRA-01), Nachführung ADR-Index (W1), Abgleich mit ADR-007 nach dessen Vorlage.

## Auswirkungen auf das Backlog

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| INFRA-05 | Signatur, SBOM, Provenance; Offline-Verifikation mit getrenntem Anker | ADR-007 | Negativtests OPS-OFF-05 grün |
| INFRA-13 | On-Prem-Bundle, `onprem-bundle.yml`, Installation und Upgrade offline | INFRA-05, PRIV-01 | RG-11, RG-12, T15 erfüllt |
| INFRA-15 (neu, Nummer durch Integrator; INFRA-14 ist in der Infrastrukturplanung Abschnitt 20 bereits vergeben) | `gatewayctl`: Prüfung, Vorprüfung, Upgrade-Pfad, Rückfall, Diagnosepaket mit Allowlist | INFRA-13 | OPS-OFF-11, -12, -13 getestet; Canary-Suche im Diagnosepaket leer |
| INFRA-16 (neu, Nummer durch Integrator) | Kompatibilitätsmatrix und Referenzaufbau mit GPU | LAI-Spike | Matrix mit gemessenen Werten veröffentlicht |
| LAI-08 / LAI-09 | gehärteter Inferenzcontainer; Modell-Bundle mit Manifest und Lizenz | ADR-003 | T19, T20, `ModelPinMismatch`-Test grün (`docs/design/pipeline/classifier/port-vertrag.md`) |
| AUD-01 | Exportadapter On-Prem in getrennten Kundenspeicher oder Sicherung (Festlegung 6) | ADR-006 | Export im Referenzaufbau ohne Internet geprüft |
| OPS-01 | Startprüfungen 7.1, Runbooks RB-05, RB-06, RB-14, Installationsleitfaden | INFRA-15 | jeder Prüfcode mit Test |
| D1 (Hinweis) | Start mit getrenntem Netz und Demo-Anbieter einmal durchspielen, im Demo-Protokoll vermerken | D1-01, D1-07 | Vermerk vorhanden; kein T15-Anspruch |
