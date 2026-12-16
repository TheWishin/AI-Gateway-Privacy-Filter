# ADR-001: Modularer Monolith (Schnitt, Modulgrenzen, Kriterien für eine Aufteilung)

Version 0.1 (Entwurf Konzeptionsphase) · 15.12.2026 · Team Gateway AI — Software-Architekt · Bezug: Master-Spezifikation v0.2

## Status

| Feld | Wert |
|---|---|
| Status | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| Datum des Entscheids | 15.12.2026 (Team); Freigabe am Phasentor 1 offen |
| Ticket | ARCH-01 (Master v0.2 §11), ARCH-02 (`docs/architecture/architekturvalidierung.md` Abschnitt 14) |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-002, ADR-003, ADR-004, ADR-005, ADR-007, ADR-008 (Verträglichkeit siehe Abschnitt «Konsequenzen») |

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | Software-Architekt |
| Beteiligte Fachrollen | Security Engineer, Privacy Engineer, DevOps/Platform Engineer, Performance/Capacity Engineer, Local-AI/ML Engineer |
| Annahme durch | Chefarchitekt/PO (kein Entscheid, den die Spezifikation dem Auftraggeber vorbehält) |

## Kontext

Zu entscheiden ist, wie Gateway AI in Laufzeiteinheiten und Code-Module geschnitten wird, welche Abhängigkeiten zwischen den Modulen erlaubt sind und woran eine spätere Aufteilung gemessen wird. Der Entscheid ist jetzt nötig, weil Phasentor 1 heute Nacht schliesst und der Demo-Schnitt D1 (Charter §13) direkt danach auf dieser Struktur gebaut wird. Was im ersten Commit nicht als Modulgrenze angelegt ist, wird unter Zeitdruck nicht nachgezogen (RISK-ARCH-09).

Betroffene Stellen:

- Master v0.2 §02 «Architekturentscheidung»: modularer Monolith für API, Control Plane und Privacy Engine; lokaler Inferenzserver als isolierter Dienst im internen Netz; Classifier und lokaler Generationsserver mit getrennten Rollen; Aufteilung erst bei gemessenem Bedarf; Daten- und Admin-Ebene über getrennte Routen, Berechtigungen und Netzwerkregeln; optional dedizierte Datenebene je Kunde.
- Master v0.2 §02 «Trust Boundaries», «Request Lifecycle»; Master v0.2 §03 «Detector-Port», «Fail closed»; Master v0.2 §04 «Audit und Fehler»; Master v0.2 §05 «Tenant Enforcement»; Master v0.2 §08 «Baseline», «Local AI Deployment»; Master v0.2 §12 Monorepo-Struktur.
- Charter H2 (Monorepo gemäss §12) und H3 (Privacy Engine als reine Bibliothek mit Ports/Adaptern); Charter §9 (Mehranbieter-Ziel) und §13 (Demo D1).
- Anforderungen CON-037, CON-038 (`docs/requirements/anforderungskatalog-teil-a.md`); Invarianten INV-ARCH-01 bis INV-ARCH-07 (`architekturvalidierung.md` Abschnitt 3); Gaps GAP-ARCH-06, GAP-ARCH-11, GAP-ARCH-13, GAP-INF-02, GAP-SEC-01, GAP-SCL-04; Risiken RISK-ARCH-01, RISK-ARCH-09, RISK-DATA-07.

Randbedingungen und Annahmen:

1. ANNAHME: Team in der Grösse von Master v0.2 §11 (zwei Entwickler plus punktuelle Fachrollen); eine Codebasis, ein Release-Takt.
2. Der Durchsatz ist durch die lokale Klassifizierung begrenzt, nicht durch Gateway-CPU oder Datenbank (`skalierbarkeit-und-kapazitaet.md` Abschnitt 1, Rechnung ohne Messung). Messwerte der lokalen KI: ausstehend (`docs/architecture/spike-lokale-ki-ergebnisse.md` liegt nicht vor).
3. Demo D1 ist kein Produktivsystem, verarbeitet nur synthetische Daten und darf bewusst vereinfachen (Charter §13); die Vereinfachungen sind unten als Abweichungen benannt.

## Entscheidungstreiber

1. Sicherheitsinvarianten technisch durchsetzbar: fail closed, keine Rohtexte in Logs, Mandantentrennung, Trennung Daten-/Admin-Ebene, isolierte Inferenz (Master v0.2 «Verbindliche Leitplanken», §04).
2. Kleiner Schadensradius: Rohtext, Provider-Secrets und Egress nur dort, wo sie gebraucht werden (RISK-ARCH-01).
3. Prüfbarkeit: Privacy Engine ohne GPU, Netz und Datenbank testbar; Grenzen als CI-Gate statt Konvention.
4. Umsetzbarkeit mit kleinem Team und Demo-Termin 15.12.2026 abends.
5. Gleiches Artefakt für SaaS, dedizierte Instanz und On-Prem/offline (Master v0.2 §08 Varianten A und B).
6. Umkehrbarkeit: spätere Auslagerung einzelner Module ohne Neuschreiben.
7. Betriebsaufwand und Kosten (qualitativ).

## Optionen

### Option A: Modularer Monolith, ein Image, Prozessrollen, Inferenz getrennt

Ein Python-Image enthält Data Plane, Control Plane, Privacy Engine, Provider-Adapter und Audit als getrennte Module mit erzwungenen Importregeln. Beim Start wählt eine Einstellung die Prozessrolle `data`, `control` oder `jobs` (`architekturvalidierung.md` 4.4). Profil `split` startet die Rollen als getrennte Prozesse mit eigenen DB-Rollen und Netzwerkregeln; Profil `all-in-one` startet einen Prozess mit weiterhin getrennten Routern, Pools und DB-Rollen. Der Inferenzserver für die Klassifizierung ist immer ein eigener Dienst im internen Netz ohne Egress. Externer Provider-Verkehr läuft nur aus der Rolle `data` über einen Egress-Proxy mit Host-Allowlist.

### Option B: Microservices von Anfang an

Eigene Dienste für Data-Plane-API, Control Plane, Privacy-Service, Provider-Router, Audit-Service und Inferenz, je mit eigenem Deployment, eigener Datenbankrolle oder Datenbank und interner API.

### Option C: Monolith mit separat deploybarer Datenebene je Kunde

Eine zentrale Control Plane und Datenbank für alle Kunden; je Kunde eine eigene Data-Plane-Instanz (Gateway-API, Privacy Engine, Router), die ihre Konfiguration von der zentralen Control Plane bezieht. Entspricht der wörtlichen Lesart von Master v0.2 §02 «optional dedizierte Datenebene je Kunde».

### Option D: Einfacher Monolith ohne Rollen, Grenzen nur per Konvention

Ein Prozess, ein Paket, Struktur über Ordner und Review. Entspricht dem, was Demo D1 von aussen zeigt, ohne die Grenzen technisch zu prüfen.

## Trade-offs

| Kriterium | A modularer Monolith | B Microservices | C Datenebene je Kunde | D einfacher Monolith |
|---|---|---|---|---|
| Sicherheit und Invarianten | gut: Grenzen per Importvertrag, Rollen trennen Egress, Secrets, DB-Rechte; Restrisiko: `all-in-one` hält mehrere DB-Zugänge in einem Prozess (RISK-DATA-07) | gut auf Netzebene; mehr interne Schnittstellen, an denen Rohtext übertragen, geloggt oder fehlerhaft autorisiert werden kann | Data Plane physisch je Kunde getrennt; zentrale Control Plane bleibt geteilt, Policies und Audit weiter nur durch RLS getrennt | schwach: Egress, Secrets und Admin-Funktionen in einem Prozess, Grenzen erodieren unbemerkt |
| Datenschutz (Rohtext-Zone) | Rohtext nur im Speicher von `data` und Inferenzserver | Rohtext zusätzlich auf internen Leitungen zwischen API, Privacy-Service und Router | wie A je Kunde; zusätzlicher Konfigurationskanal zentral → Kunde | Rohtext im einzigen Prozess, der auch Admin-Sessions bedient |
| Aufwand und Komplexität | gering bis mittel: Importverträge, Rollen-Wiring, zwei Compose-Profile | hoch: Service-zu-Service-Auth, verteilte Fehler- und Timeout-Semantik für fail closed, verteiltes Tracing ohne Inhalte | mittel bis hoch: Synchronisationsprotokoll Control Plane → Data Plane, Versionsdrift je Kunde | sehr gering |
| Betrieb SaaS | ein Image, wenige Prozesse; horizontale Skalierung von `data` erst nach dem Dispatcher (S-01, GAP-SCL-04) | viele Deployments, eigene Überwachung je Dienst | eine Data-Plane-Flotte je Kunde, zentrale Komponente als Einzelpunkt für alle | ein Prozess; Rollen nicht getrennt skalierbar |
| Betrieb On-Prem/offline | Profil `all-in-one`, wenige Container, offline-tauglich | ungeeignet für kleine Kundenserver | ohne zentrale Control Plane nicht offline lauffähig | einfach, aber ohne Rollentrennung |
| Durchsetzung Daten-/Admin-Trennung | Fähigkeits-Schnitt mit getrennten Prozessen, DB-Rollen und Netzwerkregeln im Profil `split` | vollständig | Data Plane getrennt, Admin zentral | nur Routen |
| Umkehrbarkeit | hoch: reiner Kern und Ports erlauben Auslagerung als dünne Dienst-Hülle | Zusammenlegen später aufwendig | Rückbau auf Option A möglich, Sync-Protokoll bleibt Altlast | gering: Entflechtung erst nach Umbau |
| Demo-Termin D1 | erreichbar mit `all-in-one` | nicht erreichbar | nicht erreichbar | erreichbar, aber ohne Nachweis der Grenzen |
| Kosten (qualitativ) | niedrig: wenige Laufzeiteinheiten; GPU dominiert | hoch: Mehrfachkosten für Laufzeit, Überwachung, Betrieb | mittel bis hoch: eine Data Plane je Kunde plus zentrale Teile | am niedrigsten, aber Folgekosten durch späteren Umbau |

Vor- und Nachteile in Worten:

- **A** löst den Konflikt zwischen kleinem Team und harter Rollentrennung: Code bleibt eine Einheit, die Laufzeit trennt nach Fähigkeit. Nachteil: Im Profil `all-in-one` schützt die Rollentrennung vor Logikfehlern und Injection, nicht vor einer Kompromittierung des Prozesses. Die Importverträge sind eine Entwicklungsleitplanke, keine Sicherheitsgrenze gegen böswilligen Code.
- **B** bietet die stärkste Isolation und unabhängige Skalierung. Der Preis ist ein verteiltes System, in dem fail closed über mehrere Netzwerk-Hops gelten muss, Rohtext zwischen Diensten fliesst und jede interne Schnittstelle eine eigene Logging- und Fehlerdisziplin braucht. Für die erwartete Engstelle (Inferenz; gerechnet, noch nicht gemessen) bringt B nichts, weil diese in A bereits getrennt ist.
- **C** adressiert Kunden, die eine physisch getrennte Datenverarbeitung verlangen. Die zentrale Control Plane bleibt aber gemeinsamer Vertrauensbereich für Policies, Schlüsselverwaltung und Audit, und das Synchronisationsprotokoll ist neue Angriffsfläche. Den Kundenbedarf deckt die dedizierte Vollinstanz aus demselben Image besser (`docs/design/platform/ops/bereitstellungsvarianten.md`, AV-OPS-01).
- **D** ist am schnellsten, macht aber die Trennung Daten-/Admin-Ebene (Master v0.2 §02) und die Reinheit der Privacy Engine (Charter H3) unprüfbar.

## Entscheid

Gewählt wird **Option A**. B wird verworfen, weil der Mehraufwand an der erwarteten Engstelle (Inferenz, bereits getrennt) weder Durchsatz- noch Sicherheitsgewinn bringt und fail closed über verteilte Aufrufe schwerer nachweisbar ist. C wird für den MVP verworfen; der Bedarf «dedizierte Verarbeitung je Kunde» wird über die Variante `dedicated` als vollständiger Stack aus demselben Image gedeckt. D wird verworfen, weil die Grenzen ab dem ersten Commit maschinell geprüft werden müssen.

### Regeln des Entscheids

1. **Ein Artefakt:** ein Gateway-Image für alle Rollen und Varianten; keine variantenabhängigen Codepfade in der Anfrageverarbeitung.
2. **Prozessrollen:** `data` (Rohtext, Classifier, Provider-Egress), `control` (Admin-API, Login, Konfiguration schreiben), `jobs` (Einmalbefehle: Reconciler, Retention, Löschaufträge). Zwischen `data` und `control` gibt es keine direkten Aufrufe; Kopplung nur über versionierte Konfiguration in der Datenbank.
3. **Schnitt nach Fähigkeit, nicht nach URL-Präfix:** Was Rohtext, Classifier, Provider-Secrets lesend oder Egress berührt, gehört zur Rolle `data`, auch Preview und Verbindungstest einer Modellroute (GAP-ARCH-06).
4. **Profile:** `split` für SaaS-Pilot, Staging und Produktion; `all-in-one` für Entwicklung, Demo D1 und kleine On-Prem-Installationen. Ein Profilwechsel ändert keinen Code.
5. **Inferenzserver getrennt:** Der Classifier-Inferenzserver läuft immer als eigener Dienst im internen Netz, ohne Egress, ohne Token, nur über eine fest konfigurierte interne Adresse erreichbar (Master v0.2 §03 «Detector-Port», §08 «Local AI Deployment»). Ein lokaler Generationsserver ist eine Modellroute hinter dem Provider-Port mit eigener Konfiguration, nie derselbe Client wie der Classifier.
6. **Egress:** nur die Rolle `data`, nur über den Egress-Proxy mit Host-Allowlist; `control` und `jobs` haben keine externe Route.
7. **Aufteilung** nur über einen neuen ADR mit Messbericht und Threat-Model-Delta (CON-038); Auslöser siehe unten.

### Modulgrenzen

| Modul | Paket (Vorschlag, Bezeichner englisch) | Verantwortung | Darf nicht |
|---|---|---|---|
| Gateway / Data Plane | `gateway.api.data`, Chat-Route von `gateway.api.bff`, `gateway.application.data` | HTTP-Bindung und striktes Parsing von `/v1/*`, Preview und Chat-Route des BFF; Orchestrierung des Lifecycles L1 bis L12 | SQL, httpx oder Provider-Formate kennen; Control-Plane-Module importieren |
| Control Plane | `gateway.api.control`, Login/Callback/Logout von `gateway.api.bff`, `gateway.application.control` | Policies, Schlüssel, Routen, Provider-Konfiguration, Audit-Abfrage, Login und Session | Classifier oder Provider aufrufen; Provider-Secrets lesen |
| Privacy Engine | `packages/privacy` (`gw_privacy`) | Normalisierung mit Offset-Mapping, Rule Scanner, Validierung des Classifier-Resultats, Vereinigung, Policy-Auswertung, Transformation, Egress-Recheck, Output-Filter; definiert den Port `LocalClassifier` | Netz, Datenbank, Dateien, Logging, Uhrzeit oder Zufall ausser über Parameter; `gateway` importieren |
| Inferenz-Adapter | `packages/inference` (`gw_inference`) | HTTP-Aufruf des Inferenzservers, Rohresultat mit Abschlussgrund und Modell-Digest zurückgeben | Resultate interpretieren oder reparieren; Datenbank, `gateway` |
| Provider-Adapter | `gateway.adapters.providers` | je Wire-Format ein Adapter hinter `ProviderPort` (Demo-Anbieter ohne Netz, OpenAI, Anthropic, Gemini); nimmt nur `ApprovedEgressPayload` mit `CanonicalRequest`, liefert `CanonicalResponse` | andere Adapter importieren; Persistenz; Fallback auf andere Route oder Region |
| Audit | Port und Belege in `gateway.domain.audit`, Adapter `gateway.adapters.persistence.audit` mit eigener Schreibrolle und eigenem Pool | Ereignisse `request.started`, `egress.authorized`, `request.completed`; Belege `EgressAuthorization`, `AuditCompletionReceipt` | Inhalte, Treffertexte oder Prompt-Hashes speichern; UPDATE/DELETE |
| Domain | `gateway.domain` | Fachtypen, Ports, Fehlercodes, Belege | Frameworks importieren |
| Plattform | `gateway.platform` | Konfiguration, ereignisbasiertes Logging mit Allowlist, Metriken, Deadline | Fachtypen kennen |
| Composition Root | `gateway.bootstrap` | Wiring je Rolle, Startup-Selbstprüfung | Geschäftslogik |
| Weboberfläche | `apps/web` | statische SPA, Zugriff nur über den aus `packages/contracts` erzeugten Client | eigene Server-Laufzeit, Speicherung von Chatinhalten |
| Inferenzserver (Dienst) | eigener Container, kein Python-Modul | Klassifizierung mit gepinntem Modell | Egress, Tools, Logs von Inhalten, persistente Prompt-Caches |

Erlaubte Abhängigkeiten (Pfeil = darf importieren bzw. aufrufen; alles nicht Gezeichnete ist verboten):

```mermaid
flowchart TB
    boot["gateway.bootstrap"]
    apid["api.data"]
    apic["api.control"]
    apib["api.bff<br/>Login: Rolle control, Chat-Route: Rolle data"]
    jobs["gateway.jobs"]
    appd["application.data"]
    appc["application.control"]
    dom["gateway.domain<br/>Ports, Belege, Audit-Port"]
    prov["adapters.providers"]
    pers["adapters.persistence<br/>inkl. audit"]
    adx["adapters.oidc, secrets, counters, classifier"]
    plat["gateway.platform"]
    priv["gw_privacy<br/>reiner Kern"]
    inf["gw_inference"]
    infsrv[("Inferenzserver<br/>eigener Dienst, internes Netz")]
    eproxy[("Egress-Proxy<br/>Allowlist")]

    boot --> apid & apic & apib & jobs & prov & pers & adx
    apid --> appd
    apic --> appc
    apib --> appd & appc
    jobs --> appc
    appd --> dom & priv
    appc --> dom & priv
    prov --> dom & priv
    pers --> dom
    adx --> dom & inf
    inf --> priv
    dom --> priv
    boot & apid & apic & apib & jobs & appd & appc & prov & pers & adx --> plat
    inf -.->|"HTTP, nur Rolle data"| infsrv
    prov -.->|"HTTP, nur Rolle data"| eproxy
```

`api.bff` ist wie in `architekturvalidierung.md` 4.3 ein eigenes Paket; welche seiner Routen ein Prozess bedient, legt `gateway.bootstrap` je Rolle fest (H5-Auflage 4 in `architekturvalidierung.md` Abschnitt 8). Die Chat-Route darf keine Control-Plane-Mutation auslösen, die Login-Routen rufen weder Classifier noch Provider auf.

Importregeln: IR-01 bis IR-09 aus `architekturvalidierung.md` 6.3 gelten unverändert (unter anderem IR-01/IR-02 Reinheit von `gw_privacy`, IR-06 Unabhängigkeit Data/Control, IR-07 Control ohne Provider- und Classifier-Adapter, IR-09 Logging nur in `platform.observability`). Ergänzt werden:

| ID | Regel | Durchsetzung |
|---|---|---|
| IR-10 | Provider-Adapter sind voneinander unabhängig; kein Adapter importiert `adapters.persistence` oder `adapters.classifier` | import-linter `independence`, `forbidden` |
| IR-11 | `gw_privacy` wird von Provider-Adaptern nur für Typen (`ApprovedEgressPayload`, `CanonicalRequest`) genutzt; Konstruktion der Belege nur im Ursprungsmodul | AST-Fitnesstest in `tests/architecture` |
| IR-12 | `apps/web` greift nur über den generierten Client aus `packages/contracts` auf das Gateway zu | Lint-Regel im Frontend (Werkzeug im Repo-Skeleton festlegen) |

### Sicherheitsinvarianten

| Invariante | Quelle | Umsetzung im Schnitt | Nachweis |
|---|---|---|---|
| Fail closed, kein Fallback | Master v0.2 §03 «Fail closed», §08 | der Provider-Port verlangt `ApprovedEgressPayload` (Aufbau) und `EgressAuthorization` (Versand, W-12); unerwartete Ausnahmen werden zentral zur Sperre; keine Schalter, die Recheck, Output-Filter oder Audit abschalten; Provider-Adapter ohne Routenwechsel | Fehlerpfad-Matrix (T03, T10, T16), mypy strict |
| Keine Rohtexte in Logs, Traces, Fehlern | Master v0.2 «Verbindliche Leitplanken», §04 | Logging nur über `platform.observability` mit Allowlist (IR-09); `SensitiveText`; Fehlerobjekte ohne Freitext; Privacy Engine ohne Log-Seiteneffekt | Canary-Harness (T08, T19) |
| Privacy Engine ohne Netz-, DB- und Log-Seiteneffekte | Charter H3, INV-ARCH-05 | IR-01, IR-02; Unit-Tests von `gw_privacy` mit blockiertem Socket und fehlschlagendem Log-Handler | CI-Gate |
| Mandantentrennung | Master v0.2 §05, §01 P02 | `TenantContext` nur aus `IdentityPort`; DB-Rolle je Prozessrolle; Tenant-Kontext je Transaktion | T05 je Route |
| Trennung Daten-/Admin-Ebene | Master v0.2 §02 | Rollen `data`/`control` mit getrennten Routern, DB-Rollen, Secret-Rechten (lesen/schreiben) und Netzwerkregeln; IR-06, IR-07 | ARCH-09: `control` hat nachweislich weder Egress noch Classifier-Zugriff |
| Inferenz isoliert | Master v0.2 §02, §03, §08 | eigener Dienst, internes Netz, kein Egress, gepinnter Digest; Readiness von `data` nur bei passendem Digest | T19, Netzwerktest |
| Egress nur geprüft und nur zu freigegebenen Hosts | Master v0.2 §02 Schritt 6, §04 SSRF | nur Rolle `data`, nur über Egress-Proxy; httpx mit `follow_redirects=False`, `trust_env=False` | T07 |

### Auslöser für eine Aufteilung

Startwerte sind ANNAHMEN aus `architekturvalidierung.md` 10.1 und `skalierbarkeit-und-kapazitaet.md` 11; sie werden nach dem ersten Lasttest auf Referenzhardware in diesem ADR als Validierungsergebnis nachgetragen. Ein Auslöser gilt als erfüllt, wenn die Schwelle in der Spitzenstunde an mindestens fünf Arbeitstagen überschritten wird. Alle Messgrössen sind Metadaten ohne Inhalte. S-01 übernimmt 60 % aus `skalierbarkeit-und-kapazitaet.md` 11; `architekturvalidierung.md` 10.1 nennt 70 % mit der Reaktion «mehr Worker». Weil zusätzliche Worker ohne Dispatcher den Inferenzdienst überbuchen (GAP-SCL-04), gilt hier die strengere Schwelle.

| Nr. | Messgrösse | Schwelle (Startwert, ANNAHME) | Erste Reaktion ohne Aufteilung | Aufteilung, wenn die Reaktion nicht reicht |
|---|---|---|---|---|
| S-01 | Data Plane braucht mehr als einen Worker (CPU eines Workers, oder aktiv/aktiv verlangt) | CPU über 60 % | – | sofort: Dispatcher als eigene Prozessrolle für die globale Classifier-Warteschlange (GAP-SCL-04) |
| S-02 | Verzögerung der Ereignisschleife p95 bei Classifier-Auslastung unter 50 % | über 50 ms | Musterbudget; weitere Worker der Rolle `data` erst mit Dispatcher (S-01) | Regel-Scan dauerhaft über 50 % der Worker-CPU → Privacy Engine als eigener Dienst |
| S-03 | Classifier-Auslastung oder Wartezeit p95 der Prüfung | über 60 % bzw. über 2 s | Slots, Limits, weitere GPU im Pool (ADR-003) | keine Aufteilung des Monolithen: Inferenz ist bereits getrennt |
| S-04 | Audit-Schreiblatenz p95 | über 100 ms | Indizes, Partitionierung (Master v0.2 §05) | nur Abschluss-Anreicherung asynchron; Start- und Freigabe-Ereignis bleiben synchron |
| S-05 | Admin-Abfragen erhöhen Commit-p95 der Data Plane | über 20 ms | Indizes, Zeitfenster begrenzen | Lesereplikat für Control Plane und Exporte |
| S-06 | Sicherheitsprüfung oder Kunde verlangt, dass nur eine minimale Komponente Internet-Egress hat und der Egress-Proxy nicht genügt | Befund im Review oder Vertrag | Egress-Proxy mit Allowlist | Provider-Router als eigener Prozess aus demselben Image |
| S-07 | Zweiter Nutzer der Privacy Engine mit eigener Skalierung (Datei-Pipeline, MCP-Gateway) | zwei Laufzeiten mit unabhängigem Lastprofil | Bibliothek einbinden | Privacy Engine als Dienst; Datei-Parser und OCR laufen unabhängig davon nie im `data`-Prozess |
| S-08 | Release-Takt oder Zone für Admin und Datenpfad unterschiedlich | Anforderung aus Betrieb | Profil `split` | keine Code-Aufteilung nötig |
| S-09 | Mehr als zwei Teams mit unabhängigen Releases | Koordinationsaufwand bremst messbar (Durchlaufzeit von Pull Requests) | Paketverantwortung, CODEOWNERS | Aufteilung entlang der bestehenden Pakete |

## Validierung

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| Importverträge IR-01 bis IR-12 als CI-Gate | je Regel ein Negativbeispiel lässt die CI fehlschlagen | Software-Architekt | ARCH-03 | offen |
| Reinheit `gw_privacy` zur Laufzeit | Unit-Tests laufen mit blockiertem Socket und fehlschlagendem Log-Handler grün | Software-Architekt, Security Engineer | ARCH-03 | offen |
| Rollentrennung im Profil `split` | Rolle `control` erreicht weder Egress-Proxy noch Inferenzserver; Rolle `data` hat keine Schreibrechte auf Policies | DevOps/Platform Engineer | ARCH-09 | offen |
| Demo D1 im Profil `all-in-one` | ein Startbefehl; Privacy Engine, Provider-Adapter und Audit liegen in getrennten Modulen; Importverträge grün | Software-Architekt | ARCH-03, Demo-Umsetzung | offen |
| Canary über Normal-, Fehler- und Absturzpfade | kein Marker in Logs, Telemetrie, Datenbank, Zähler, Inferenzserver-Logs | Security Engineer, QA/Test Engineer | ARCH-04 | offen |
| Stufenmetriken für S-01 bis S-05 | Dashboard zeigt alle Messgrössen aus der Auslösertabelle, ohne Inhalte und ohne Mandanten-Label | Performance/Capacity Engineer | ARCH-12 | offen |
| Lasttest auf Referenzhardware | Schwellen S-01 bis S-05 bestätigt oder korrigiert und hier nachgetragen | Performance/Capacity Engineer | SCL-10 | offen; Messwerte ausstehend |

Widerlegt wird der Entscheid, wenn (a) die Rollentrennung im Profil `split` nicht ohne Codeverzweigung erreichbar ist, (b) eine Sicherheitsprüfung verlangt, dass Rohtext-Verarbeitung und Provider-Egress in getrennten Prozessen laufen, oder (c) S-02 bereits im Pilot greift.

## Konsequenzen

**Positiv:** Ein Image und eine Codebasis; Privacy Engine ohne GPU und ohne Datenbank testbar; Daten-/Admin-Trennung ab Pilot durch Prozesse, DB-Rollen und Netzwerkregeln; dieselbe Struktur trägt SaaS, `dedicated` und On-Prem; Auslagerung einzelner Module ist eine dünne Dienst-Hülle um bestehende Ports.

**Negativ und Restrisiken:** Im Profil `all-in-one` liegen Zugangsdaten mehrerer DB-Rollen, Provider-Secrets und Admin-Funktionen in einem Prozess (RISK-ARCH-01, RISK-DATA-07); das ist für Demo und kleine On-Prem-Installationen akzeptiert und dort zu dokumentieren. Importverträge prüfen statische Importe, nicht dynamische Aufrufe; Fitnesstests decken nur einen Teil ab. Eine prozesslokale Classifier-Warteschlange ist nicht global (GAP-SCL-04): bis zum Dispatcher (S-01) läuft genau ein Data-Plane-Worker je Inferenz-Pool.

**Folgearbeiten:** Repo-Skeleton als uv-Workspace mit den Paketen oben; Compose-Profile `all-in-one` und `split`; Readiness-Semantik je Rolle; DB-Rollen je Prozessrolle (ADR-005); Runbooks für Rollen-Deployment.

**Auswirkungen auf Sicherheit und Datenschutz:** Die Vertrauensgrenze `data` ↔ `control` (TB-10 in `architekturvalidierung.md` 4.5; Nummernkonflikt siehe W-11) wird verbindlich: Kopplung nur über versionierte Konfiguration. Rohtext-Zone bleibt auf Endgerät, Ingress, `data`-Prozess und Inferenzserver beschränkt. Egress wird vom Prozess auf den Egress-Proxy verlagert.

### Betriebs- und Kostenfolgen (qualitativ)

| Variante | Laufzeiteinheiten | Betrieb | Kosten (qualitativ; Zahlen im internen Dokument, nicht im Repo) |
|---|---|---|---|
| Demo D1 | ein Gateway-Prozess (`all-in-one`) mit eingebauter Weboberfläche, SQLite; optional Ollama als eigener Prozess | ein Startbefehl, keine Hochverfügbarkeit | vernachlässigbar ausser Entwicklungs-GPU |
| SaaS `shared` | Rollen `data` (mehrere Instanzen erst nach Dispatcher), `control`, `jobs`; Inferenzserver; PostgreSQL; Egress-Proxy; Ingress | Rollen getrennt skalier- und überwachbar; ein Image, ein Release für alle Mandanten | GPU dominiert; Gateway-Prozesse und Datenbank fallen gegenüber der Inferenz wenig ins Gewicht; Egress-Proxy ist ein zusätzliches, kleines Bauteil |
| `dedicated` | wie `shared`, je Kunde ein vollständiger Stack | je Kunde Wartungsfenster und Versionsstand führen | steigt linear mit der Kundenzahl, vor allem durch GPU je Kunde |
| On-Prem/offline | `all-in-one` oder `split` auf einem Host, Inferenz auf Kunden-GPU, PostgreSQL aus dem Bundle | Kunde betreibt; wenige Container senken Supportaufwand; offline-tauglich (ADR-008) | Hardware beim Kunden; für LeLu Aufwand für Bundle, Signatur und Kompatibilitätsmatrix |

### Verträglichkeit mit ADR-002 bis ADR-004

| ADR | Anforderung aus ADR-001 | Verträglich, wenn |
|---|---|---|
| ADR-002 Identitätsanbieter | Identität nur über `IdentityPort`; Login, Callback und Logout in Rolle `control`; IdP-Token bleiben serverseitig | der gewählte IdP per OIDC angebunden wird; der lokale Demo-Administrator aus D1 bleibt ein Demo-Adapter hinter demselben Port und geht nicht in den Pilot |
| ADR-003 Lokaler Inferenzadapter | Inferenzserver als eigener Dienst; Adapter in `gw_inference` liefert Rohresultat; Validierung im Kern | jede Laufzeit (Ollama, llama.cpp-Server, vLLM) hinter `LocalClassifier` passt; die Wahl ändert den Schnitt nicht; Batching und Pool berühren nur S-01 und S-03 |
| ADR-004 Hosting und Provider-Verträge | private Zonen für App, Inferenz und Daten; Egress-Proxy; Profil `split` | der Hoster interne Netze ohne Egress und eine GPU-Instanz getrennt vom Gateway erlaubt; Provider-Verträge wirken nur auf Routenkonfiguration und Allowlist, nicht auf Module |

### Benannte Widersprüche zu vorhandenen Dokumenten

| Nr. | Dokument und Aussage | Widerspruch | Behandlung in diesem ADR |
|---|---|---|---|
| W-01 | Master v0.2 §02: Trennung über «getrennte Routen, Berechtigungen und Netzwerkregeln» | Routen in einem Prozess teilen DB-Rolle, Secrets und Egress (`architekturvalidierung.md` AE-05) | Änderungsvorschlag: Schnitt nach Fähigkeit mit Prozessrollen (Regel 3) |
| W-02 | Master v0.2 §08 Baseline: «separate Egress-Policy nur für Router» | Router ist ein Modul, keine Netzwerkeinheit (GAP-INF-02, GAP-SEC-01). `infrastrukturplanung.md` schlägt «Router als eigener Prozess» vor, `threat-model.md` E-01 und `architekturvalidierung.md` AE-23 den Egress-Proxy | Egress-Proxy für den MVP; Router-Prozess nur bei Auslöser S-06 |
| W-03 | Charter §13 D1: ein Prozess liefert API und Weboberfläche, SQLite | `architekturvalidierung.md` 4.2: Ingress liefert die SPA, Profil `split`; Master v0.2 §05: PostgreSQL mit RLS | D1 = Profil `all-in-one` mit Persistenz-Adapter SQLite nur für das Demo; RLS und DB-Rollen-Trennung sind in D1 nicht nachgewiesen und im Demo als Grenze auszuweisen; ab Pilot PostgreSQL. D1 hat keinen Egress-Proxy und keine Netzwerktrennung der Rollen (Regeln 5 und 6 gelten dort nur auf Modulebene): Standard ist der Demo-Anbieter ohne Netz, echte Anbieter nur mit Schlüssel des Kunden und synthetischen Daten (Charter §13) |
| W-04 | `skalierbarkeit-und-kapazitaet.md` Abschnitt 1 Nr. 8: im Pilot ein einzelner Data-Plane-Worker | `architekturvalidierung.md` 7.6: «mehrere Worker je Instanz» | ein Worker je Inferenz-Pool bis zum Dispatcher (S-01); 7.6 Regel (1) gilt erst danach |
| W-05 | Master v0.2 §01 P05 (zwei OpenAI-kompatible Adapter, weitere Provider erst P11); `architekturvalidierung.md` AE-14, H7: ein OpenAI-kompatibler Adapter mit zwei Profilen | Charter §9 und §13 verlangen Adapter für OpenAI, Anthropic, Gemini und einen Demo-Anbieter | je Wire-Format ein Adapter hinter `ProviderPort` mit kanonischem Modell (`kanonisches-anfrage-und-antwortmodell.md`), IR-10 |
| W-06 | Master v0.2 §02: «optional dedizierte Datenebene je Kunde» | `bereitstellungsvarianten.md` AV-OPS-01 definiert `dedicated` als vollständigen Stack | ADR-001 stützt AV-OPS-01; Option C ist für den MVP verworfen |
| W-07 | Master v0.2 §12 Monorepo | `packages/inference`, `tests/architecture`, `tools/fake_provider` fehlen dort | Ergänzungen aus `architekturvalidierung.md` 6.1 übernommen (Änderungsvorschlag zu H2) |
| W-08 | Master v0.2 §03 Detector-Port liefert `DetectionResult` | `architekturvalidierung.md` AE-21: Adapter liefert Rohresultat | ADR-001 legt nur fest, dass die Validierung im Kern liegt; Signatur entscheidet ADR-003 |
| W-09 | Master v0.2 §05 «Tenant Enforcement» und `anforderungskatalog-teil-a.md` DAT-024: «Auth-Service» | im Monolithen gibt es keinen eigenen Auth-Dienst | Auth als Modul plus eigene DB-Rolle (`datenmodell-und-mandantentrennung.md`), kein eigener Dienst |
| W-10 | `docs/adr/README.md` Statuswerte («Angenommen», «Entwurf») | Status dieses ADR lautet «Angenommen (Team), vorbehaltlich Freigabe am Phasentor» | Integrator ergänzt den Statuswert im Index |
| W-11 | `architekturvalidierung.md` 4.5: TB-10 = `data` ↔ `control` | `threat-model.md` vergibt TB-10 an «Build und Lieferkette» | ADR-001 meint die Grenze `data` ↔ `control`; Integrator vereinheitlicht die TB-Nummern |
| W-12 | `architekturvalidierung.md` 6.2: `ProviderPort.complete(...) -> ProviderRawResponse` | `port-provider-adapter-und-fehlerklassen.md` ÄV-1: Port `ProviderAdapter` mit `build_request`, `send`, `parse_response` | ADR-001 legt nur Modulgrenze und Belegpflicht fest (sendender Aufruf verlangt `EgressAuthorization`); Name und Methodenschnitt folgen ÄV-1, `ProviderPort` steht hier als Sammelbegriff |

## Quellen

1. Master-Spezifikation v0.2, §02, §03, §04, §05, §08, §11, §12 (internes Dokument, Stand 14.12.2026).
2. `docs/architecture/architekturvalidierung.md`, Abschnitte 2, 3, 4.2 bis 4.5, 6, 7.6, 10.1, 11, 12.
3. `docs/architecture/skalierbarkeit-und-kapazitaet.md`, Abschnitte 1, 8, 9, 11, 12.
4. `docs/architecture/tech-stack-und-lizenzen.md`, Abschnitte 2 und 9.
5. `docs/architecture/datenmodell-und-mandantentrennung.md` (DB-Rollen, RISK-DATA-07).
6. `docs/design/platform/ops/bereitstellungsvarianten.md`, Abschnitte 2 und 3.
7. `docs/design/providers/kanonisches-anfrage-und-antwortmodell.md`, Abschnitt 1.
8. `docs/security/threat-model.md` (GAP-SEC-01, E-01); `docs/infrastructure/infrastrukturplanung.md` (GAP-INF-02).
9. import-linter 2.17 (BSD-2-Clause), Vertragstypen Forbidden, Protected, Layers, Independence; externe Pakete nur auf Wurzelebene und nur mit `include_external_packages`: https://pypi.org/pypi/import-linter/json, https://import-linter.readthedocs.io/en/stable/contract_types/forbidden/, https://import-linter.readthedocs.io/en/stable/get_started/configure/ (Abruf 15.12.2026). Ob import-linter Module der Standardbibliothek erfasst (IR-02): UNVERIFIZIERT (Modellwissen), Klärung in SPIKE-ARCH-01.

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Profil im SaaS-Pilot | (a) `split`; (b) `all-in-one` | (a): kleinerer Schadensradius bei geringem Mehraufwand |
| 2 | Redundanz der Rolle `data` im Pilot | (a) ein Worker, Dispatcher erst bei S-01; (b) Dispatcher vor Pilot bauen | (a), solange keine Verfügbarkeitszusage über einen Worker hinaus gemacht wird |
| 3 | Nummern ADR-015 (Modulgrenzen) und ADR-022 (dedizierte Data Plane) aus `architekturvalidierung.md` Abschnitt 11 | (a) in ADR-001 aufgehen lassen; (b) eigene ADRs | (a): Inhalt ist hier entschieden; Integrator vergibt die Nummern nicht separat |
| 4 | Schwellen S-01 bis S-05 | (a) Startwerte bis zum Lasttest; (b) vor Pilot messen | (b) als Gate vor Pilot, (a) für Demo D1 |

## Auswirkungen auf das Backlog

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| ARCH-03 | Repo-Skeleton als uv-Workspace mit den Paketen dieses ADR, Importverträge IR-01 bis IR-12, Fitnesstests, Laufzeittest der Reinheit | ARCH-02 | jede Regel hat ein Negativbeispiel, das die CI fehlschlagen lässt |
| ARCH-09 | Prozessrollen `data`/`control`/`jobs`, Compose-Profile `all-in-one` und `split`, Readiness je Rolle | ARCH-03 | Netzwerktest: `control` ohne Egress und ohne Classifier-Zugriff |
| ARCH-12 | Stufenmetriken und Auswertung S-01 bis S-05 | ARCH-05 | Dashboard zeigt alle Auslöser ohne Inhalte |
| ARCH-13 (neu, Nummer durch Integrator) | Provider-Adapter je Wire-Format hinter `ProviderPort`, Demo-Anbieter als Standard, IR-10 | ARCH-03, ROUTE-01 | Adapter unabhängig testbar; kein Adapter erreicht das Netz ohne `ApprovedEgressPayload` |
| ARCH-14 (neu, Nummer durch Integrator) | Demo D1: Profil `all-in-one`, SQLite-Persistenz-Adapter hinter denselben Ports, sichtbare Kennzeichnung der Grenzen (keine RLS, ein Prozess) | ARCH-03 | `docker compose up` oder Startskript startet D1; Importverträge grün |
| SCL-10 | Lasttest auf Referenzhardware, Nachtrag der Schwellen in diesem ADR | ARCH-12, ADR-003 | Validierungstabelle oben ergänzt |
