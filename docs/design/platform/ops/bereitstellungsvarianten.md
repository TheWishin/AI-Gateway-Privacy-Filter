# Bereitstellungsvarianten: gemeinsamer Dienst, dedizierte Instanz, On-Premises

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §01 P05/P09, §02 (Architekturentscheidung, Trust Boundaries), §04, §05 (Tenant Enforcement), §08 (Varianten, Local AI Deployment, Baseline, Release Gate), ADR-004/007/008; `docs/infrastructure/infrastrukturplanung.md` Abschnitte 3, 6, 9, 14, 15

## 1. Zweck und Abgrenzung

Dieses Dokument legt je Bereitstellungsvariante die Betriebsentscheide fest: welche Komponente wo läuft, wer sie betreibt, wo Geheimnisse, Datenbank, Sicherungen und der lokale Klassifizierer liegen und welche Isolationsstufe gilt. Es dient als Auswahlhilfe für Pilotkunden und als Bezugspunkt der übrigen Betriebsdokumente unter `docs/design/platform/ops/`.

Netzwerkzonen Z1–Z7, Flussmatrix F01–F14, Egress-Klassen E1–E4, Topologien T-1/T-2 und Plattformentscheid P1 stammen aus der Infrastrukturplanung und werden hier nur referenziert, nicht wiederholt.

**Kein produktiver Betrieb ohne Freigabe.** Dieses Dokument bereitet den Betrieb vor. Keine der drei Varianten ist gebaut, gemessen oder freigegeben. Pentest und rechtliche Prüfung sind offen und nicht ersetzbar.

Kennzeichnungen: **Annahme** = begründeter Vorschlag ohne Vorgabe der Spezifikation. **Änderungsvorschlag** = Abweichung oder Ergänzung gegenüber der Spezifikation, zu entscheiden per ADR. Preise und Kosten behandelt dieses Dokument nicht (internes Dokument, nicht im Repo).

## 2. Die drei Varianten

| Kürzel | Variante | Bezug | Kurzbeschreibung | Stand |
|---|---|---|---|---|
| `shared` | Gemeinsamer Dienst | §08 Variante A | Ein Stack in der freigegebenen Region Schweiz für mehrere Mandanten; Trennung logisch | Zielbild für den Pilot |
| `dedicated` | Dedizierte Instanz je Kunde | §02 «optional dedizierte Datenebene je Kunde» | Ein eigener vollständiger Stack je Kunde beim selben Hoster, betrieben durch LeLu | nicht MVP (Architekturvalidierung AE-06, ADR-022); hier als Zielbild beschrieben |
| `onprem` | On-Premises mit eigener GPU | §08 Variante B, §01 P09 | Ein Stack auf Hardware des Kunden im Kundennetz; offline-tauglich | Zielbild; Betriebsmodell gemäss ADR-008 offen |

Abgrenzung zum Demo-Schnitt D1 (Charter §13): Das Demo (ein Prozess, SQLite, lokaler Demo-Administrator, Demo-Anbieter ohne Netzwerk) ist keine der drei Varianten und kein Pilotbetrieb. Es läuft nur mit synthetischen Daten und wird nicht produktiv bereitgestellt. Die Regeln R-01, R-02, R-04 und R-06 aus Abschnitt 5 gelten trotzdem schon für das Demo; R-01 gilt dort für den zugeschalteten Klassifizierer. Ohne zugeschaltetes Modell nutzt D1 die sichtbar gekennzeichnete Namensheuristik (Charter §13).

Der Konfigurationswert `deployment_variant` (`shared`, `dedicated`, `onprem`) ist ein Startparameter des Stacks. Er steuert Voreinstellungen und Startprüfungen (Abschnitt 7), keine Sicherheitslogik in der Anfrageverarbeitung. Er wird bei der Installation gesetzt; ein Wechsel ist ein Neuaufbau, keine Konfigurationsänderung im Betrieb (**Annahme**; verhindert, dass ein `onprem`-Stack als `shared` gestartet die Prüfung `START_EGRESS_PROFILE` umgeht).

**Änderungsvorschlag AV-OPS-01 (Umfang der dedizierten Instanz):** §02 spricht nur von einer dedizierten *Datenebene*. Dieses Dokument definiert `dedicated` als vollständigen Stack (Datenebene, Control Plane, Datenbank, Klassifizierer, Schlüssel). Begründung: Eine dedizierte Datenebene mit geteilter Datenbank oder geteilter Control Plane würde die Mandantentrennung für Audit, Policies und Schlüssel weiterhin allein auf RLS stützen und den Prüfaufwand um eine zusätzliche Mischtopologie erhöhen. Ein vollständiger Stack nutzt dieselbe Topologiedefinition wie `shared` (Plattformentscheid P1). Eine Mischform mit geteiltem Klassifizierer steht unter «Offene Punkte» (OP-02).

## 3. Vergleichstabelle

| Merkmal | `shared` | `dedicated` | `onprem` |
|---|---|---|---|
| Mandantentrennung | logisch: Identität → Tenant serverseitig, PostgreSQL RLS, getrennte DB-Rollen (§05) | physisch je Kunde: eigene VMs, eigene Netze, eigene Datenbank; RLS bleibt zusätzlich aktiv | physisch: eigener Stack im Kundennetz; RLS bleibt aktiv |
| Anzahl Mandanten je Stack | mehrere | genau einer (Startprüfung R-07) | genau einer (Startprüfung R-07) |
| Standort der Daten (Metadaten, Audit, Policies) | freigegebene Region Schweiz | freigegebene Region Schweiz, eigenes Projekt/Konto je Kunde beim Hoster (**Annahme**) | Rechenzentrum oder Serverraum des Kunden |
| Standort der Rohtexte | nur flüchtig im RAM von Gateway und Klassifizierer in der Region Schweiz | wie `shared`, aber auf Hosts nur dieses Kunden | nur flüchtig im RAM auf Hosts des Kunden |
| Verarbeitungsort des Modells (transformierter Text) | gemäss gewählter Anbieter-Route, nicht automatisch Schweiz (R-02) | wie `shared` | lokaler Generationsserver beim Kunden; externer Anbieter nur nach bewusster Freigabe (R-03) |
| Betreiber | LeLu KLG | LeLu KLG | Kunde (Empfehlung E-10 a); LeLu liefert Bundle und Runbooks |
| Hardware-Eigentum | Hoster | Hoster | Kunde |
| Identitätsanbieter | OIDC-Anbieter gemäss ADR-002; ein IdP-Mandant bzw. eine Verbindung je Kunde (**Annahme**) | wie `shared` oder IdP des Kunden per OIDC-Föderation | IdP des Kunden im Kundennetz |
| Geheimnisspeicher (Empfehlung E-09, ADR-007 offen) | K1: Envelope-Verschlüsselung mit KMS des Hosters; ein KMS-Schlüssel je Umgebung | K1 mit eigenem KMS-Schlüssel je Kunde | K3: lokale Envelope-Verschlüsselung; Hauptschlüssel in Verwahrung des Kunden |
| Datenbank | PostgreSQL mit RLS, verwaltet oder selbst betrieben (E-04) | eigene Datenbankinstanz je Kunde | PostgreSQL-Container aus dem Bundle auf dem Host des Kunden |
| Sicherungen | verschlüsselt, zweiter Standort in der freigegebenen Region; Wiederherstellung durch LeLu | wie `shared`, je Kunde getrennt mit eigenem Sicherungsschlüssel | verschlüsselte Dumps auf das Sicherungsziel des Kunden; Wiederherstellung durch den Kunden |
| Klassifizierer-Hardware | GPU-Host des Hosters (`infer`-VM, T-2), von allen Mandanten gemeinsam genutzt | eigene GPU-VM oder eigener GPU-Server je Kunde | GPU des Kunden auf dem Gateway-Host (T-1) |
| Lokaler Generationsserver | optional (F08) | optional | Standardroute (§08 Variante B); auch sie erst nach ausdrücklicher Freigabe mit eigener Policy (§01 P05, §03 «Lokale Route ist keine pauschale Ausnahme») |
| Ausgehende Verbindungen | E1 Anbieter, E2 Identität, E3 Plattform, E4 Hoster-Dienste; alles über Allowlist | wie `shared`, Allowlist nur mit Routen dieses Kunden | Standard: keine nach aussen; nur Kunden-IdP, NTP und Sicherungsziel im Kundennetz. Anbieter-Egress nur mit Profil `external-route` |
| Aktualisierungsweg | Pipeline → Staging → manuelle Freigabe → Rollout durch LeLu; alle Mandanten gleichzeitig | wie `shared`, je Kunde eigenes Wartungsfenster; Versionsstand je Kunde geführt | signiertes Offline-Bundle; Prüfung, Installation und Rückfall durch den Kunden mit `gatewayctl` (Arbeitstitel) |
| Überwachung | durch LeLu in Z7; nur Metadaten | durch LeLu, je Kunde getrennte Sichten | durch den Kunden; keine Telemetrie, kein Lizenz-Heartbeat, keine automatische Update-Suche |
| Supportzugriff | Operatorrolle, befristet, nur mit Kundengenehmigung, protokolliert, keine Rohtexte (§04 Rollen) | wie `shared` | kein Fernzugriff als Standard; Diagnosepaket mit Allowlist, das der Kunde vor Weitergabe einsieht |
| Isolationsstufe | I1 | I2 | I3 |
| Verantwortungsteilung Kunde/Betreiber | Kunde: Nutzer, Rollen, Policies, Anbieter-Verträge und -Schlüssel. LeLu: alles vom Ingress bis zur Sicherung | wie `shared`; Kunde bestimmt zusätzlich Wartungsfenster und Anbieter-Allowlist | Kunde: Hardware, Betriebssystem, GPU-Treiber, Netz, IdP, Schlüssel, Sicherung, Überwachung, Einspielen der Updates. LeLu: Bundle, SBOM, Signaturen, Runbooks, Kompatibilitätsmatrix |

### 3.1 Isolationsstufen

| Stufe | Definition | Was geteilt wird | Was nie geteilt wird |
|---|---|---|---|
| I1 logisch | Trennung durch serverseitige Tenant-Zuordnung, RLS und Autorisierung | Hosts, Prozesse, Klassifizierer, Datenbankinstanz, KMS-Schlüssel der Umgebung, Egress-Proxy | Anbieter-Schlüssel (je Mandant eigenes Chiffrat), Policies, Audit-Zeilen, Zähler-Namensräume |
| I2 dedizierter Stack | eigener Stack je Kunde, vom selben Betreiber im selben Rechenzentrum betrieben | Betreiberpersonal, Pipeline, Images (gleiche Digests), Management-Werkzeuge, physische Infrastruktur des Hosters | VMs, Netze, Datenbank, KMS-Schlüssel, Sicherungsschlüssel, GPU-Arbeitsspeicher, Egress-Allowlist |
| I3 Kundenhoheit | eigener Stack auf Hardware und im Netz des Kunden | Images und Bundle (gleiche Digests) | alles zur Laufzeit; LeLu hat keinen Zugang |

Grenze von I1: Ein Fehler in der Tenant-Zuordnung oder dynamisches SQL kann die logische Trennung unterlaufen (RISK-DATA-01). Der gemeinsame Klassifizierer darf weder Verlauf noch Cache zwischen Tenant-Kontexten wiederverwenden (§10 T18). Grenze aller Stufen: Bei kompromittiertem Host kann Software allein keine Vertraulichkeit garantieren (§02 Trust Boundaries).

## 4. Komponenten und Vertrauensgrenzen je Variante

Die acht Vertrauensbereiche nach §02 sind: Client, IdP, Gateway, Detector, DB, Secret Store, Provider, Observability. Jedes Diagramm zeigt sie als eigene Kästen; die umschliessenden Rahmen zeigen, wer betreibt. Gestrichelte Pfeile sind optional oder Betriebsflüsse.

### 4.1 `shared` (Isolationsstufe I1)

```mermaid
flowchart LR
  subgraph KUNDEN["Kunden A und B (je eigener Vertrauensbereich)"]
    CA["Clients Kunde A"]
    CB["Clients Kunde B"]
  end
  IDP["IdP (OIDC)"]
  subgraph CH["Freigegebene Region Schweiz, Betreiber LeLu"]
    ING["Ingress Z1"]
    subgraph GWB["Gateway Z2 (alle Mandanten)"]
      GW["Gateway: Data Plane, Control Plane"]
      RT["Provider Router"]
    end
    DET["Detector Z3: Klassifizierer, GPU gemeinsam, kein Egress"]
    DB[("DB Z4: PostgreSQL, RLS je Tenant")]
    SEC["Secret Store Z7: KMS des Hosters"]
    OBS["Observability Z7: nur Metadaten"]
    EP["Egress-Proxy Z6: Allowlist"]
  end
  PRV["Provider: freigegebene Modelle, Region je Route dokumentiert"]
  CA -->|"TLS"| ING
  CB -->|"TLS"| ING
  ING --> GW
  GW -->|"Rohtext nur im RAM"| DET
  GW --> DB
  GW -->|"nur transformierte Payload"| RT
  RT --> EP
  GW -->|"OIDC"| EP
  EP --> IDP
  EP -->|"E1"| PRV
  RT -.->|"Schlüssel entpacken, E4 über Egress-Proxy"| SEC
  OBS -.->|"Scrape"| GW
```

### 4.2 `dedicated` (Isolationsstufe I2)

```mermaid
flowchart LR
  CL["Clients des Kunden"]
  IDP["IdP: Betreiber-IdP oder Kunden-IdP per Föderation"]
  subgraph CH["Freigegebene Region Schweiz, Betreiber LeLu"]
    subgraph STK["Stack Kunde A: eigenes Projekt, eigene Netze"]
      ING["Ingress Z1, eigener Hostname"]
      subgraph GWB["Gateway Z2 (ein Mandant)"]
        GW["Gateway: Data Plane, Control Plane"]
        RT["Provider Router"]
      end
      DET["Detector Z3: eigene GPU, kein Egress"]
      DB[("DB Z4: eigene Instanz, RLS aktiv")]
      EP["Egress-Proxy Z6: Allowlist nur dieses Kunden"]
      SEC["Secret Store: eigener KMS-Schlüssel"]
    end
    STB["Stack Kunde B: baugleich, keine Netzverbindung zu Stack A"]
    OBS["Observability Z7 des Betreibers: nur Metadaten, Sicht je Kunde"]
  end
  PRV["Provider: nur vom Kunden freigegebene Routen"]
  CL -->|"TLS"| ING
  ING --> GW
  GW -->|"Rohtext nur im RAM"| DET
  GW --> DB
  GW -->|"nur transformierte Payload"| RT
  RT --> EP
  GW -->|"OIDC"| EP
  EP --> IDP
  EP -->|"E1"| PRV
  RT -.->|"Schlüssel entpacken, E4 über Egress-Proxy"| SEC
  OBS -.->|"Scrape"| GW
  OBS -.->|"Scrape"| STB
```

Die Observability-Zone und die Pipeline bleiben in I2 gemeinsame Betreiberkomponenten. Sie sehen nur Metadaten gemäss Allowlist und dürfen in keinen Stack schreiben ausser über den freigegebenen Rollout.

### 4.3 `onprem` (Isolationsstufe I3)

```mermaid
flowchart LR
  subgraph KN["Kundennetz, Betreiber Kunde"]
    CL["Clients im Kundennetz"]
    IDP["IdP des Kunden"]
    OBS["Observability des Kunden: nur Metadaten"]
    BKT["Sicherungsziel des Kunden"]
    subgraph HOST["Gateway-Host des Kunden (T-1)"]
      ING["Ingress Z1, Zertifikat aus Kunden-PKI"]
      subgraph GWB["Gateway Z2"]
        GW["Gateway: Data Plane, Control Plane"]
        RT["Provider Router"]
      end
      DET["Detector Z3: Klassifizierer auf Kunden-GPU, kein Egress"]
      GEN["Lokaler Generationsserver Z3, kein Egress"]
      DB[("DB Z4: PostgreSQL, RLS aktiv")]
      SEC["Secret Store: lokale Envelope-Verschlüsselung, Hauptschlüssel beim Kunden"]
      EP["Egress-Proxy Z6: nur mit Profil external-route"]
    end
  end
  PRV["Provider extern: nur bei bewusster Freigabe"]
  LELU["LeLu: liefert signiertes Bundle auf getrenntem Weg, kein Netzzugang"]
  CL -->|"TLS"| ING
  ING --> GW
  GW -->|"Rohtext nur im RAM"| DET
  GW --> DB
  GW -->|"OIDC"| IDP
  GW -->|"nur transformierte Payload"| RT
  RT -->|"lokale Route"| GEN
  RT -.->|"Schlüssel entpacken"| SEC
  DB -.->|"verschlüsselte Dumps"| BKT
  OBS -.->|"Scrape"| GW
  RT -.->|"nur external-route"| EP
  EP -.->|"E1, Allowlist des Kunden"| PRV
  LELU -.->|"Offline-Bundle, kein Datenfluss zurück"| HOST
```

## 5. Regeln, die in allen Varianten gelten

1. **R-01 Kein Fail-open.** Fällt Klassifizierer, Datenbank (Audit-Start), Zählerdienst, Router, Egress-Proxy oder Geheimnisspeicher aus, wird jede davon abhängige Anfrage blockiert (Zählerdienst: Vorschlag aus GAP-INF-14). Keine Variante kennt einen Schalter, der die Prüfung überspringt, und keine automatische Ausweichroute auf einen anderen Anbieter, eine andere Region oder einen Cloud-Klassifizierer (§03 Fail closed, §08).
2. **R-02 Schweizer Gateway ist nicht Schweizer Modellverarbeitung.** Ein Schweizer Gateway bedeutet nicht automatisch Schweizer Modellverarbeitung (§08 Varianten). Der Verarbeitungsort hängt allein von der gewählten Anbieter-Route ab und wird je Route dokumentiert und dem Kunden angezeigt. Das gilt für `shared`, `dedicated` und für `onprem` mit externer Route.
3. **R-03 Externe Modelle bei On-Premises nur bewusst freigegeben.** `onprem` wird ohne Anbieter-Egress ausgeliefert. Eine externe Route entsteht nur durch drei ausdrückliche Schritte des Kunden: Profil `external-route` aktivieren, Zielhost in die Allowlist des Egress-Proxys eintragen, Route in der Control Plane freigeben. Fehlt einer der drei Schritte, bleibt die Route blockiert.
4. **R-04 Klassifizierer nie in der Cloud.** Der Klassifizierer läuft in jeder Variante beim selben Betreiber und im selben internen Netz wie das Gateway, bleibt aber ein eigener Vertrauensbereich (§02 Trust Boundaries: Gateway und Detector getrennt); ohne Egress und ohne Inhaltsprotokolle (§02 Stack «Keine Cloud-Klassifizierung», §08 Local AI Deployment).
5. **R-05 Gleiche Artefakte.** Alle Varianten nutzen dieselben Images mit denselben Digests und dieselbe Compose-Topologie (P1). Unterschiede liegen ausschliesslich in Konfiguration, Profilen, Verteilung auf Hosts (T-1/T-2) und Betreiber. Einzige Ausnahme: ein verwalteter Datenbankdienst bei `shared`/`dedicated` (E-04) ersetzt den PostgreSQL-Container.
6. **R-06 Keine Rohtexte ausserhalb des RAM.** Gilt unverändert; die Variante ändert nur, auf wessen Hosts der flüchtige Rohtext liegt.
7. **R-07 Einmandanten-Prüfung.** Bei `dedicated` und `onprem` verweigert der Stack den Start, wenn mehr als ein aktiver Tenant in der Datenbank existiert, und die Control Plane lehnt das Anlegen eines zweiten ab (**Annahme**; setzt AE-06 «per Konfiguration an einen Tenant bindbar» um).
8. **R-08 RLS bleibt immer aktiv.** Auch bei einem einzigen Mandanten laufen dieselben RLS-Policies und DB-Rollen. Es gibt keinen Codepfad ohne Tenant-Kontext; sonst wären die Tests T05 nur für `shared` aussagekräftig.
9. **R-09 Tenant aus der Identität.** In keiner Variante stammt der Tenant aus einem Client-Header oder aus dem Hostnamen allein. Bei `dedicated` ist der eigene Hostname eine zusätzliche Netzgrenze, kein Ersatz für die Zuordnung über die Identität.

## 6. Entscheidungstabelle: welche Variante für welchen Kundenbedarf

Jede Zeile ist eine Ja/Nein-Frage, die der Kunde mit einem Dokument oder einer technischen Tatsache belegen kann. Treffen mehrere Zeilen zu, gilt die strengste zutreffende Mindestvariante (`onprem` vor `dedicated` vor `shared`), unabhängig von der Zeilenreihenfolge. Ist die Mindestvariante durch ein Ausschlusskriterium (X-01 bis X-05) gesperrt, kommt nur eine strengere Variante in Frage, nie eine schwächere; sonst kein Pilot. Kosten sind kein Kriterium dieser Tabelle.

| Nr. | Prüfbares Kriterium | Nachweis | Mindestvariante |
|---|---|---|---|
| K-01 | Eine interne Weisung oder ein Vertrag verbietet, dass Rohtexte das eigene Netz verlassen, auch flüchtig | Weisung, Vertragsklausel | `onprem` |
| K-02 | Der Zielbetrieb hat keine Internetverbindung oder darf keine haben | Netzkonzept des Kunden | `onprem` |
| K-03 | Kein Dritter darf administrativen Zugang zu den Hosts haben | Betriebsvorgabe des Kunden | `onprem` |
| K-04 | Zugelassen sind ausschliesslich Modelle, die im eigenen Netz des Kunden laufen | Modellfreigabeliste des Kunden | `onprem` |
| K-05 | Der Kunde verlangt, dass Schlüssel und Sicherungen ausschliesslich in seiner Verwahrung liegen | Schlüsselkonzept des Kunden | `onprem` |
| K-06 | Der Kunde verlangt getrennte Hosts, Datenbank und Schlüssel, akzeptiert aber LeLu als Betreiber | Vertrags- oder Auditanforderung | `dedicated` |
| K-07 | Der Kunde verlangt ein eigenes Wartungsfenster oder eine von ihm freigegebene Version | Change-Vorgabe des Kunden | `dedicated` |
| K-08 | Der Kunde verlangt eine eigene Egress-Allowlist, die keine Routen anderer Kunden enthält | Netz- oder Lieferantenvorgabe | `dedicated` |
| K-09 | Die gemessene Last des Kunden würde die Latenzziele anderer Mandanten auf dem gemeinsamen Klassifizierer gefährden | Lastmessung gemäss Kapazitätsleitfaden | `dedicated` |
| K-10 | Der Kunde will den eigenen IdP im eigenen Netz ohne Erreichbarkeit aus dem Internet nutzen | IdP-Architektur des Kunden | `onprem` |
| K-11 | Keines der Kriterien K-01 bis K-10 trifft zu und logische Mandantentrennung (I1) ist akzeptiert | schriftliche Bestätigung im Pilotvertrag | `shared` |

Ausschlusskriterien (Variante kommt nicht in Frage, unabhängig vom Bedarf):

| Nr. | Kriterium | Schliesst aus | Grund |
|---|---|---|---|
| X-01 | Kunde hat kein Personal für Betriebssystem, GPU-Treiber, Sicherung und Überwachung | `onprem` | Verantwortung liegt beim Kunden (E-10 a) |
| X-02 | Kunde hat keine GPU, die die Kompatibilitätsmatrix erfüllt, und beschafft keine | `onprem` | Klassifizierer-Latenz nicht erreichbar; CPU-Betrieb ist nicht gemessen |
| X-03 | Kunde will produktive besonders schützenswerte Personendaten verarbeiten | alle | nicht im MVP (Leitplanke); die Variante ändert das nicht |
| X-04 | Kunde erwartet, dass die Wahl einer Schweizer Variante die Modellverarbeitung in der Schweiz hält | keine, aber Erwartung ist zu korrigieren | R-02 |
| X-05 | `dedicated` ist noch nicht nachgewiesen (SEC-014) | `dedicated` für den ersten Pilot | nicht MVP (AE-06) |

Hinweis für Pilotgespräche: Die Tabelle beschreibt technische Eignung. Ob eine Variante die rechtlichen Pflichten eines Kunden erfüllt, ist nicht Gegenstand dieses Dokuments (rechtliche Prüfung erforderlich).

## 7. Betriebsentscheide je Variante

### 7.1 Voreinstellungen und Startprüfungen

Der Stack prüft beim Start die Konfiguration gegen `deployment_variant`. Schlägt eine Prüfung fehl, startet der Gateway-Prozess nicht und meldet nur den Prüfcode (kein Inhalt, keine Geheimnisse).

| Prüfcode | Prüfung | `shared` | `dedicated` | `onprem` |
|---|---|---|---|---|
| `START_TENANT_COUNT` | höchstens ein aktiver Tenant (R-07) | entfällt | zwingend | zwingend |
| `START_SECRET_BACKEND` | Geheimnisspeicher erreichbar und vom erwarteten Typ | `kms` | `kms`, Schlüssel-ID nicht identisch mit einem anderen Stack | `local-envelope`; Hauptschlüssel verfügbar (Datei mit Rechten 0400 oder hardwaregebunden, K3) |
| `START_EGRESS_PROFILE` | Egress-Proxy-Konfiguration passt zum Profil | nur Einträge der Klassen E1, E2, E4; keine Wildcards | wie `shared`, nur Routen dieses Kunden | ohne `external-route` ist die Anbieter-Allowlist (E1) leer und der Egress-Proxy für Anbieter-Hosts läuft nicht; der Ausgang zum Kunden-IdP bleibt auf dessen Host beschränkt |
| `START_TELEMETRY_OFF` | keine Telemetrie-, Update- oder Lizenzendpunkte konfiguriert | zwingend | zwingend | zwingend |
| `START_DETECTOR_LOCAL` | Klassifizierer-Adresse liegt im internen Netz, kein öffentlicher Hostname | zwingend | zwingend | zwingend |
| `START_MODEL_DIGEST` | Digest des geladenen Modells entspricht dem Manifest | zwingend | zwingend | zwingend; Modell aus Offline-Bundle |
| `START_SWAP_COREDUMP` | Swap und Core Dumps deaktiviert (§02 Schritt 8) | zwingend | zwingend | zwingend; Abweichung blockiert den Start, keine Warnung |
| `START_FAKE_PROVIDER` | Fake Provider nicht aktiv | zwingend in Production | zwingend in Production | zwingend nach Abnahme |

**Annahme:** Die Prüfcodes sind Vorschläge und werden mit dem Dokument zu Start- und Abschaltverhalten abgeglichen.

### 7.2 Topologie und Betreiberaufgaben

| Aufgabe | `shared` | `dedicated` | `onprem` |
|---|---|---|---|
| Topologie | T-2 (getrennte VMs `app`, `infer`, `data`, `mgmt`) | T-2 je Kunde; `mgmt` gemeinsam (**Annahme**) | T-1 Einzelhost als Standard |
| Provisionierung | OpenTofu durch LeLu | dasselbe Modul, ein Arbeitsbereich je Kunde | durch den Kunden; Ansible-Rollen als optionale Härtungshilfe |
| Betriebssystem- und Treiberpatches | LeLu | LeLu | Kunde, innerhalb der Kompatibilitätsmatrix |
| TLS-Zertifikate | LeLu (ACME über E3) | LeLu; eigener Hostname je Kunde | Kunde, aus eigener PKI |
| Rotation der Geheimnisse | LeLu gemäss Rotationsplan | LeLu, je Kunde protokolliert | Kunde mit Runbook; LeLu sieht keine Geheimnisse |
| Sicherung und Wiederherstellungstest | LeLu | LeLu, je Kunde eigenes Protokoll | Kunde; Wiederherstellungstest ist Teil der Abnahme |
| Modellaktualisierung | Rollout durch LeLu nach Benchmark-Freigabe | wie `shared`, Zeitpunkt je Kunde | getrenntes Modell-Bundle mit Manifest; kein Download zur Laufzeit |
| Alarmierung | LeLu | LeLu | Kunde; LeLu liefert Alarmregeln als Vorlage |
| Meldung eines Sicherheitsvorfalls | LeLu an Kunde | LeLu an Kunde | Kunde intern; LeLu informiert über Schwachstellen im Bundle auf dem vereinbarten Kanal |
| Zeitsynchronisation | NTP über E3 | NTP über E3 | NTP des Kunden |

### 7.3 Aktualisierung bei `onprem` ohne Rückkanal

Weil `onprem` keine Telemetrie kennt, weiss LeLu nicht, welche Version ein Kunde betreibt. Daraus folgt:

1. LeLu veröffentlicht je Release Versionshinweise mit Sicherheitseinstufung und unterstütztem Upgrade-Pfad.
2. Sicherheitsrelevante Releases werden dem benannten Kontakt des Kunden aktiv mitgeteilt (Kanal vertraglich festgelegt).
3. Der Kunde bestätigt das Einspielen ausserhalb des Produkts. Das Produkt meldet nichts zurück.
4. Ein Stack, der älter ist als der unterstützte Upgrade-Pfad, wird nicht per Sprung aktualisiert; `gatewayctl` verweigert das Upgrade mit einem Prüfcode.

## 8. Abweichungen gegenüber den Release-Gate-Punkten (§08)

Nummern RG-01 bis RG-13 gemäss Infrastrukturplanung Abschnitt 14. «gleich» bedeutet: Nachweis wie dort beschrieben.

| Nr. | Nachweis | `shared` | `dedicated` | `onprem` |
|---|---|---|---|---|
| RG-01 | Netzwerkdiagramm | gleich | zusätzlich je Kunde: Nachweis, dass zwischen den Stacks keine Route besteht | Referenzdiagramm von LeLu; das Ist-Diagramm des Kundennetzes erstellt der Kunde |
| RG-02 | IaC-Review | gleich | Review des Moduls einmal; Plan-Ausgabe je Kunde als Evidenz | entfällt für LeLu; ersetzt durch Review von Bundle, Compose-Dateien und `gatewayctl` |
| RG-03 | Region-/Subprozessor-Liste | gleich | je Kunde eigene Liste (nur dessen Routen) | LeLu ist ohne Betriebszugriff; Liste führt der Kunde. LeLu liefert die Liste der im Bundle enthaltenen Drittkomponenten |
| RG-04 | Restore-Protokoll | gleich | je Kunde ein Protokoll | Kunde führt den Test durch; LeLu weist den Restore im Referenzaufbau nach |
| RG-05 | Security Scan | gleich | gleich (gleiche Digests, kein zweiter Scan) | gleich; Scan-Ergebnis zum Bundle-Stand wird mitgeliefert |
| RG-06 | Pentest-Fixliste | gleich | zusätzlich Prüfpunkt Stack-zu-Stack-Isolation | Pentest des Referenzaufbaus; die Kundenumgebung ist nicht abgedeckt, das wird ausgewiesen |
| RG-07 | Secret-Rotation | gleich | Rotation je Kunde, inklusive eigenem KMS-Schlüssel | Rotationsübung mit lokalem Hauptschlüssel (K3) im Referenzaufbau; Durchführung beim Kunden mit Runbook |
| RG-08 | Incident-Kontakte | gleich | zusätzlich benannter Kontakt je Kunde | Kontakte beider Seiten; Meldeweg ohne Fernzugriff |
| RG-09 | Rollback | gleich | Rollback je Kunde unabhängig geübt | Rollback auf vorherige Digests aus dem lokalen Bundle, offline geübt |
| RG-10 | Testnachweis | T01–T14, T16–T20 | zusätzlich Test der Startprüfung `START_TENANT_COUNT` und der Stack-Isolation | zusätzlich T15 |
| RG-11 | Offline-Installations- und Upgradetest | entfällt | entfällt | zwingend (§08 «On-prem zusätzlich») |
| RG-12 | SBOM für Kunden | entfällt als Kundenlieferung; SBOM entsteht in der Pipeline trotzdem | entfällt als Pflicht; auf Anfrage lieferbar (**Annahme**) | zwingend: SBOM je Image und Gesamt-SBOM im Bundle |
| RG-13 | Härtungsnachweis «keine Rohtexte» | gleich | gleich, je Stack | Canary-Lauf im Referenzaufbau; Swap-/Core-Dump-Status prüft `gatewayctl` beim Kunden |

**Änderungsvorschlag AV-OPS-02 (Release Gate für `dedicated`):** §08 kennt nur die Varianten A und B und damit kein Gate für die dedizierte Instanz. Vorschlag: `dedicated` erhält die Gate-Punkte von Variante A, ergänzt um zwei Nachweise: (1) Stack-zu-Stack-Isolation auf Netz-, Datenbank- und Schlüsselebene, (2) Startprüfung `START_TENANT_COUNT`. Begründung: Ohne diese Nachweise ist I2 nur behauptet.

**Änderungsvorschlag AV-OPS-03 (Geltung des Gates bei `onprem`):** Mehrere Gate-Punkte (RG-03, RG-04, RG-07, RG-08) setzen voraus, dass LeLu die Umgebung betreibt. Bei Betriebsmodell E-10 a kann LeLu sie nur im Referenzaufbau nachweisen. Vorschlag: Das Gate für `onprem` wird zweigeteilt in «Produktfreigabe durch LeLu» (Referenzaufbau, Bundle, T15, SBOM) und «Inbetriebnahme durch den Kunden» (Abnahmeprotokoll mit Restore, Rotation, Kontakten). Begründung: Sonst bleibt offen, wer welchen Nachweis schuldet (GAP-INF-13).

## 9. Bezug zu weiteren Betriebsdokumenten

| Thema | Folgedokument (unter `docs/design/platform/ops/`, Titel sinngemäss) | Was dieses Dokument vorgibt |
|---|---|---|
| Compose-Aufbau und Profile | Aufbau der Laufzeitumgebung | Profil `external-route`, eine Topologie für alle Varianten (R-05) |
| Konfiguration und Geheimnisse | Konfigurations- und Geheimnisverwaltung | `deployment_variant`, Geheimnisspeicher je Variante (K1/K3) |
| Start und Abschaltung | Start- und Abschaltverhalten | Prüfcodes aus 7.1 |
| Netzwerkgrenzen | Ausgehende Verbindungen | Egress-Klassen je Variante (Abschnitt 3) |
| Aktualisierung und Rückfall | Aktualisierung und Rückfall | Aktualisierungsweg je Variante, 7.3 |
| Installation beim Kunden | Installationsleitfaden On-Premises | Verantwortungsteilung, X-01/X-02, AV-OPS-03 |
| Dimensionierung | Kapazitätsleitfaden | K-09, Klassifizierer-Hardware je Variante |

## Offene Punkte

| Nr. | Offener Punkt | Abhängigkeit |
|---|---|---|
| OP-01 | Umfang der dedizierten Instanz bestätigen (AV-OPS-01: vollständiger Stack statt nur Datenebene) | ADR-022, GAP-RA-25, SEC-014 |
| OP-02 | Mischform prüfen: dedizierter Stack mit gemeinsam genutztem Klassifizierer-Host. Rohtexte mehrerer Kunden lägen dann flüchtig im selben GPU-Speicher; ob das noch I2 heisst, ist nicht entschieden | ADR-003, Kapazitätsmessung |
| OP-03 | Betriebsmodell `onprem` (E-10) und Zweiteilung des Release Gates (AV-OPS-03) entscheiden | ADR-008, GAP-INF-13 |
| OP-04 | Hosting-Anbieter und KMS am Standort sind nicht gewählt; ob ein KMS-Schlüssel je Kunde und ein eigenes Projekt je Kunde beim Hoster möglich sind, ist nicht geprüft | ADR-004, ADR-007, E-01 |
| OP-05 | Identitätsanbieter nicht gewählt; Föderation mit Kunden-IdP bei `shared`/`dedicated` und Verhalten bei nicht erreichbarem IdP sind nicht spezifiziert | ADR-002 |
| OP-06 | Kompatibilitätsmatrix für `onprem` (Betriebssystem, Container-Runtime, GPU, Treiber) fehlt; X-02 ist ohne sie nicht prüfbar | Messungen im Track local-ai |
| OP-07 | Verfügbarkeitsziel 99.5 % (§08) ist für keine Variante gemessen; bei `onprem` liegt die Verfügbarkeit beim Kunden und ist nicht Teil einer Zusage von LeLu | GAP-INF-06, GAP-INF-07 |
| OP-08 | Kanal für Sicherheitsmitteilungen an `onprem`-Kunden (7.3) und Unterstützungsdauer älterer Versionen sind vertraglich festzulegen | Vertragsentwurf (privat) |
| OP-09 | Keine Variante ist aufgebaut oder getestet; alle Aussagen dieses Dokuments sind Entwurf. Pentest und rechtliche Prüfung stehen aus | Phasentor |
