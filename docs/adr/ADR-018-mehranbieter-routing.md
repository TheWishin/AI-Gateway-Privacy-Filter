# ADR-018: Mehranbieter-Routing mit Modell-Alias, Regionsangabe und ohne stillen Fallback

Version 0.1 (Entwurf Feinkonzept) · 15.12.2026 · Team Gateway AI — Chefarchitekt · Bezug: Master-Spezifikation v0.2 Leitplanken, §01 P05/P11, §02 Stack und Request Lifecycle Schritte 3, 6, 7, §04 SSRF, Secret Exposure, Auth und Schlüssel, §05 `provider_configs`/`model_routes`, §06 `GET /v1/models` und Fehlervertrag, §07 Model Routes, §08 Varianten, §09 «Vor Providerfreigabe dokumentieren», §10 T07/T10; Team-Charter §5 H7, §9, §13 (Demo-Schnitt D1)

## Status

| Feld | Wert |
|---|---|
| Status | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| Datum des Entscheids | 15.12.2026 (Team); Freigabe am Phasentor 1 offen |
| Ticket | ROUTE-01; berührt API-01, DB-01, UI-01, D1-07, D1-08 |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-001 (Monolith), ADR-004 (Hosting und Provider-Verträge, geplant), ADR-007 (Schlüsselmanagement, geplant), ADR-014 (Toolchain, Port-Ort), ADR-017 (Antwortfilter), ADR-019 (Beobachtbarkeit), ADR-020 (Testarchitektur) |

> **Vermerk zur Reichweite:** Dieser ADR legt fest, *wie* das Gateway Anbieter anbindet und Anfragen leitet. Er gibt **keinen** Anbieter, kein Modell und keine Region frei. Die Freigabe einzelner Anbieter und Regionen (`approved_at`, `region_claim`, zulässige Regionen des Mandanten, Vertragsprüfung nach §09) bleibt Inhaberentscheid: für die LeLu-Plattform beim Owner LeLu KLG (ADR-004), bei Kundenschlüsseln beim Tenant owner des Kunden (OP-18-02). Solange keine Freigabe vorliegt, ist nur der Demo-Anbieter ohne Netzwerk aktiv.

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | Chefarchitekt |
| Beteiligte Fachrollen | Security Engineer, Privacy Engineer, API-Designer, Datenbank-Architekt, DevOps/Platform Engineer, QA/Test Engineer |
| Annahme durch | Chefarchitekt/PO am Phasentor; Freigabe von Anbietern und Regionen sowie OP-18-01 durch Owner LeLu KLG |

## Kontext

Charter §9 verlangt die Anbindung von Anthropic, OpenAI, Google Gemini und weiteren Anbietern über ein kanonisches Modell, schmale Adapter und ohne stillen Wechsel von Anbieter oder Jurisdiktion. Demo D1 (Charter §13) braucht Adapter für OpenAI, Anthropic und Gemini sowie einen Demo-Anbieter ohne Netzwerk als Standard. Die Spezifikation gibt die Leitplanken vor, nicht den Zuschnitt:

| Stelle | Vorgabe |
|---|---|
| Leitplanke 2 | keine ungeprüften Payloads, keine Fallbacks |
| §02 Stack | direkte Provideradapter mit engem Interface; LiteLLM nur per ADR nach Review aller Logging-, Fallback- und Proxyfunktionen; kein blindes Forwarding |
| §02 Lifecycle 3 | Policy und Modellfreigabe aus einer versionierten Momentaufnahme; bei Fehler blockieren |
| §02 Lifecycle 6 | neue allowlist-basierte Payload, feste Endpunkte, kein Client-URL-Feld, Egress nur zu freigegebenem Host/Port, Providervertrag und Modellroute aktiv prüfen, kein automatischer Regionswechsel |
| §05 | `provider_configs` (`adapter_type`, `secret_ref`, `endpoint_ref`, `region_claim`, `approved_at`, `status`), `model_routes` (`alias`, `model_id`, `data_class_limit`, `status`) |
| §06 | `GET /v1/models`: nur freigegebene Aliase, kein Secret, kein echter Endpunkt; `model` ist ein Alias; keine Retries nach unklarem Providerzustand |
| §09 | Region und Zero-Retention sind nicht aus einem Modellnamen ableitbar; ohne Prüfung bleibt die Route deaktiviert |
| §10 T07, T10 | nicht freigegebenes Modell/Region blockiert; Timeout/429/ungültige Antwort → sicherer Fehler, keine ungeprüfte Fallback-Route |
| §01 P05 / P11 | zwei OpenAI-kompatible Adapter im MVP; weitere Provider «Later» |
| Anforderungen | SEC-006 (keine automatischen Fallbacks auf andere Modelle, Provider, Routen), CON-043 (LiteLLM nur per ADR) |

Grundlage im Repository: `docs/design/providers/` (kanonisches Modell, Port und Fehlerklassen, Routing und Ausweichregeln, Schlüsselverwaltung), `docs/providers/{openai,anthropic}/adapter-spezifikation.md`, `docs/providers/eu-und-lokal/openai-kompatibler-adapter-spezifikation.md`, `docs/providers/google-gemini/api-faktenblatt.md`, Bewertung LiteLLM in `docs/architecture/tech-stack-und-lizenzen.md` Abschnitt 9.

**Entscheidungsfragen:** (1) Wie wird ein Anbieter technisch angebunden? (2) Wer wählt Anbieter, Modell und Region? (3) Wie wird die Region festgehalten? (4) Was geschieht bei Zeitüberschreitung, 429 und Ausfall?

ANNAHME A-18-1: `data_class_limit` ist eine Menge von Datenklassen aus §03 (Routing-Dokument A1).
ANNAHME A-18-2: Der Gemini-Adapter nutzt im D1 die Gemini Developer API (`generativelanguage.googleapis.com`); dort ist laut Faktenblatt keine Region über die API wählbar (`api-faktenblatt.md` Abschnitt 2).

## Entscheidungstreiber

1. Sicherheitsinvarianten: Allowlist-Payload, feste Endpunkte, kein Fallback, kein Regionswechsel, Schlüssel nie beim Client, keine Anbieterinhalte in Logs und Fehlern.
2. Spezifikationstreue zu §02 Schritt 6, §06, §09, T07, T10.
3. Prüfbarkeit: jede Route ist ohne Netz gegen einen Fake-Provider testbar; Payload byteweise vergleichbar.
4. Lieferkette: kleine, gepinnte Abhängigkeiten (`tech-stack-und-lizenzen.md` RISK-STK-01).
5. Mehranbieter-Ziel (Charter §9) mit begrenztem Wartungsaufwand je Anbieter.
6. Umsetzbarkeit im Demo D1 in einem Prozess.

## Optionen

### Option A: Direkte schmale Adapter je Wire-Format, serverseitiges Alias-Routing

Je Wire-Format ein eigener Adapter (`demo_offline`, `openai`, `anthropic`, `google_gemini`; im MVP zusätzlich `openai_compatible` mit den Profilen extern und lokal nach P05) hinter einem gemeinsamen Port auf `httpx`. Der Client sendet nur einen Alias. Das Gateway löst ihn aus der Momentaufnahme des Mandanten in genau eine Route, eine Anbieterkonfiguration und eine dokumentierte Region auf. Scheitert die Route, erhält der Client einen Fehler.

### Option B: LiteLLM als Proxy-Bibliothek

LiteLLM übernimmt Anbieterformate und Routing, entweder als Proxy-Server vor den Anbietern (B1) oder als SDK im Gateway-Prozess (B2). Fallbacks, Callbacks, Pass-through und Caching würden per Konfiguration abgeschaltet; das Gateway liefert die transformierte Anfrage und ein Modellkürzel.

### Option C: Weiterleitung mit vom Client gewähltem Modell

Der Client sendet die Modellkennung des Anbieters (Beispiel `anbieter-modell-x`). Das Gateway erkennt den Anbieter am Präfix oder über eine Tabelle, prüft die Kennung gegen eine Allowlist und leitet weiter. Es gibt keine Aliase und keine Routen im Sinn von §05.

### Option D: Ein OpenAI-kompatibler Adapter für alle Anbieter

Ein einziger Adapter spricht alle Anbieter über deren OpenAI-kompatible Schnittstellen an (Vorschlag AE-14/H7 in `architekturvalidierung.md`). Routing wie in A.

## Trade-offs

| Kriterium | A schmale Adapter | B LiteLLM | C Client wählt Modell | D ein OpenAI-Adapter |
|---|---|---|---|---|
| Allowlist-Payload (§02 Schritt 6) | je Adapter geschlossene Feldliste, byteweise testbar | abhängig von Bibliotheksverhalten; `drop_params` verwirft still | wie A möglich | eine Feldliste; Anbieter ignorieren Felder teils still |
| Kein Fallback, kein Regionswechsel | strukturell: Router kennt genau eine Route | `fallbacks`, Retry-Policies vorhanden, nur abschaltbar; Review je Version | kein Fallback, aber Modellwahl beim Client | wie A |
| Logging, Telemetrie | keine im Adapter (P-15) | Callbacks übergeben Nachrichten, sobald konfiguriert | wie A | wie A |
| SSRF, feste Endpunkte | Konstanten je `adapter_type` | `pass_through_endpoints` vorhanden; frühere Meldungen zu SSRF und Abfluss von Anbieter-Schlüsseln über Request-Parameter (`tech-stack-und-lizenzen.md` 9) | wie A | wie A |
| Freigabe nach §09, Region | Route bindet Vertrag und Region | eigenes Modellregister, doppelt zu pflegen | keine Bindung Kennung → Vertrag/Region; Kennung verleitet zur Ableitung der Region aus dem Namen (§09) | wie A |
| Lieferkette | `httpx` plus eigener Code | 3 kompromittierte Releases 2026, 45 OSV-Einträge, 26 Kernabhängigkeiten (`tech-stack-und-lizenzen.md` 9) | wie A | wie A |
| Aufwand bis D1 | vier kleine Adapter, Gemini erst mit Spezifikation | gering für Formate, hoch für Review | gering | am geringsten |
| Anbieterabdeckung | nur gebaute Adapter | sehr breit | wie A | nur Anbieter mit Kompatibilitätsschicht; Anthropic stuft seine Schicht als nicht produktionsreif ein, Gemini-Schicht ist Beta (siehe unten) |
| Wartung | je Adapter Beobachtung von API-Änderungen | Updates mit hoher Frequenz (246 Releases in 12 Monaten) | wie A | ein Adapter, aber abhängig von fremden Kompatibilitätsschichten |
| Umkehrbarkeit | hoch: Port bleibt, Adapter austauschbar | mittel: Routing und Konfiguration in fremdem Format | gering: Clients codieren Anbieterkennungen fest | hoch |

**Bewertung im Einzelnen:**

1. **A** erfüllt alle Treiber; Nachteil ist der Wartungsaufwand je Adapter und die bewusst schmale Abdeckung.
2. **B** bringt Breite, aber jede Version müsste auf Logging, Fallback, Proxy und Parameterverwerfung geprüft werden; die Konfigurationsreferenz umfasst rund 289 000 Zeichen (`tech-stack-und-lizenzen.md` 9, Stand 14.12.2026). Die Lieferkettenbefunde 2026 widersprechen Treiber 4. B1 fügt einen weiteren Netzdienst mit Zugriff auf alle Schlüssel hinzu. Verworfen für D1 und MVP (CON-043 bleibt erfüllt: Ablehnung per ADR). Neubeurteilung nur unter den Auflagen aus `tech-stack-und-lizenzen.md` 9 (nur SDK, getrennter Egress-Prozess, Hash-Pinning, verlängerter Cooldown).
3. **C** ist einfach, verletzt aber §06 («`model` ist Alias») und die Bindung an Vertrag und Region. Ein Modellwechsel beim Anbieter zwingt alle Clients zur Änderung. Verworfen.
4. **D** spart Code, hängt aber an Schichten, die die Anbieter selbst einschränken: Anthropic bezeichnet seine OpenAI-Kompatibilität als «not considered a long-term or production-ready solution for most use cases» (`anthropic/adapter-spezifikation.md` Q3); die Gemini-Schicht ist Beta, fest auf `v1beta` und ignoriert Parameter dokumentiert still (`google-gemini/api-faktenblatt.md` Abschnitt 6, Q4). Regionsrückmeldungen wie `usage.inference_geo` sind dort nicht sichtbar. Verworfen als Hauptweg; der generische OpenAI-kompatible Adapter bleibt für Anbieter, deren native Schnittstelle OpenAI-förmig ist (Mistral, EU-Hoster, lokale Server).

## Entscheid

**Option A.** Direkte schmale Adapter je Wire-Format hinter einem Port, serverseitiges Alias-Routing, genau eine Route je Alias, keine Ausweichroute. Die Regeln des Routing-Dokuments (RR-01 bis RR-12, RC-01 bis RC-06, Entscheidungstabelle E1 bis E11) und die Pflichten P-01 bis P-16 sowie die Fehlerklassen des Port-Dokuments werden übernommen, soweit unten nichts anderes steht. Abschnitt 6 des Routing-Dokuments (vereinbarte Ausweichroute) wird **nicht** übernommen (R-18-17).

### Regeln zur Alias-Auflösung

1. **R-18-01 Nur Alias.** Der Client wählt ausschliesslich einen Alias im Feld `model`. Kein Header-, Body- oder Query-Wert wählt Anbieter, Endpunkt, Region oder Modell-ID; unbekannte Felder ergeben 400 `INVALID_REQUEST` (RR-01, T07-R06).
2. **R-18-02 Eindeutigkeit.** Je `(tenant_id, alias)` höchstens eine aktive Route; mehrere aktive Treffer sperren mit Alarm (RR-02, E2).
3. **R-18-03 Auflösung aus der Momentaufnahme.** Route, Anbieterkonfiguration und Region stammen aus der versionierten Momentaufnahme nach §02 Schritt 3. Unmittelbar vor dem Verbindungsaufbau prüft der Router den Widerrufsschalter erneut (RR-10); ein Widerruf sperrt, der Router wählt keine andere Route.
4. **R-18-04 Inhalt steuert kein Routing.** Der Text der Anfrage beeinflusst die Route nie. Die Datenklassenprüfung gegen `data_class_limit` (E9) kann nur sperren, nie umleiten. Prompt Injection kann damit weder Anbieter noch Region wählen.
5. **R-18-05 Keine Lastverteilung** nach Last, Preis, Latenz oder Verfügbarkeit (RR-03).
6. **R-18-06 Alias bleibt intern.** An den Anbieter geht nur `model_id` der Route (P-04); die Antwort trägt im Feld `model` den angefragten Alias.
7. **R-18-07 `GET /v1/models`.** Liefert genau die Aliase, die für den Actor E1 bis E8 ohne Sperre durchlaufen, in der OpenAI-Listenform. Kein `model_id`, kein Endpunkt, keine `secret_ref`, kein Schlüssel, kein Vertragsstand. ANNAHME A-18-3: `owned_by` trägt einen festen Wert des Gateways, nicht den Anbieternamen; Anbieter und dokumentierte Region zeigt die Oberfläche aus der Control Plane (OP-18-04).
8. **R-18-08 Modellwechsel im Webchat** beginnt einen leeren Verlauf (`chat-ansicht.md` CHAT-R16, Empfehlung a). Kein Verlauf gelangt unbemerkt zu einem anderen Anbieter oder in eine andere Region.

### Regeln zur Regionsangabe

9. **R-18-09 Dokumentierter Anspruch.** `region_claim` ist die im Freigabeschritt dokumentierte Verarbeitungsregion laut Vertrag und Kontoeinstellung, keine Messung (RC-01, RC-06). Die Oberfläche bezeichnet sie als «dokumentierte Region laut Freigabe».
10. **R-18-10 Keine Ableitung.** `region_claim` wird nie aus `model_id`, Alias, Hostname, Antwortheadern oder Werbeangaben abgeleitet oder vorbelegt (§09, RC-02). Auch ein Regionalhost wie ein Präfix `eu.` im Hostnamen belegt keine Region.
11. **R-18-11 Geschlossene Liste.** Wertebereich nach RC-04 (`CH`, `EU`, `EEA`, `US`, `OTHER`), ergänzt um `NONE` für den Demo-Anbieter ohne Übermittlung (Änderungsvorschlag ÄV-18-01). Freitext wird abgewiesen.
12. **R-18-12 Eine Route, eine Region.** Eine Route gehört zu genau einer Anbieterkonfiguration und damit zu genau einem `region_claim`. Weder Wiederholung noch Adapter noch Konfiguration darf die Region wechseln (RR-11). Ändern sich `endpoint_ref`, `adapter_type` oder `region_claim`, fallen `approved_at` und Nachweis weg; die Konfiguration ist `disabled` bis zur neuen Freigabe (RC-03).
13. **R-18-13 Anbieterseitige Regionsparameter** (z. B. `inference_geo` bei Anthropic, Regionalhost bei OpenAI) stammen aus der freigegebenen Konfiguration und müssen zu `region_claim` passen. Endpunkte mit anbieterseitiger regionsübergreifender Verteilung werden nur freigegeben, wenn die Prüfung nach §09 ihre Region dokumentiert (RR-11, A3). Kann ein Anbieter keine Region zusichern (A-18-2), bleibt die Route deaktiviert, bis die Prüfung nach §09 eine Region dokumentiert.
14. **R-18-14 Rückmeldung des Anbieters.** Meldet der Anbieter in der Antwort eine Region, die `region_claim` widerspricht (z. B. `usage.inference_geo`), wird die Antwort nicht ausgeliefert: 502 `PROVIDER_ERROR`, interner `reason_code` `region_mismatch` (neu, ÄV-18-02), Alarm «unerwartete Region». Der Versand ist nicht rückholbar und wird im Audit mit `provider_dispatched: true` sichtbar. Fehlt die Angabe, gilt `anthropic/adapter-spezifikation.md` OP-4 (bis zur Messung zulassen mit Metrik).
15. **R-18-15 Zulässige Regionen.** Eine Route sendet nur, wenn `region_claim` in den zulässigen Regionen des Mandanten liegt (RR-07, ÄV-R2). Im D1 kommt die Liste aus der Konfiguration (ANNAHME A-18-4: Standard leer, damit ohne bewusste Einstellung nur der Demo-Anbieter nutzbar ist).

### Regeln bei Zeitüberschreitung, 429 und Ausfall

Grundlage sind Sendezustand und Fehlerklassen aus `port-provider-adapter-und-fehlerklassen.md` 5.

| Fall | Sendezustand | Gateway-Wiederholung | Öffentlich (§06) | Wechsel von Route, Anbieter, Modell, Region |
|---|---|---|---|---|
| Verbindung abgelehnt, Namensauflösung gescheitert | `not_sent` | höchstens 1, gleiche Route, innerhalb der Gesamtfrist | 502 `PROVIDER_ERROR`, `provider_dispatched: false` | nein |
| Zeitlimit beim Verbindungsaufbau | `not_sent` | höchstens 1, gleiche Route | 504 `PROVIDER_TIMEOUT`, `provider_dispatched: false` | nein |
| TLS- oder Zertifikatsfehler | `not_sent` | **keine** (R-18-16) | 502, Alarm | nein |
| Schutzschalter der Route offen, Pool erschöpft, Egress verweigert, Schlüssel nicht verfügbar | `not_sent` | keine | 502 | nein |
| Zeitlimit beim Lesen, Gesamtfrist überschritten | `unknown` | keine | 504 `PROVIDER_TIMEOUT`, `provider_dispatched: true` | nein |
| Abbruch nach Sendebeginn | `unknown` | keine | 502, `provider_dispatched: true` | nein |
| 429 des Anbieters | `sent` | keine | 502 `PROVIDER_ERROR`, `details.reason` `PROVIDER_RATE_LIMITED` (falls API-ABW-02 angenommen); `Retry-After` des Anbieters wird nicht weitergegeben | nein |
| 5xx, 4xx, 3xx des Anbieters | `sent` | keine | 502 | nein |
| 2xx mit ungültiger Antwort, Toolaufruf, mehreren Varianten | `sent` | keine | 502 | nein |
| Regionswiderspruch in der Antwort (R-18-14) | `sent` | keine | 502, Alarm | nein |

16. **R-18-16 Keine Wiederholung bei TLS-Fehlern.** Ein Zertifikatsfehler ist kein flüchtiger Zustand (`openai-kompatibler-adapter-spezifikation.md` FC-04, Routing AR-08). Abweichung vom Port-Dokument 5.2, siehe W4.
17. **R-18-17 Kein stiller Fallback.** Bei keinem Fehler wählt das Gateway eine andere Route, einen anderen Anbieter, ein anderes Modell, eine andere Region, eine lokale Route oder den Demo-Anbieter. Insbesondere antwortet bei Ausfall eines echten Anbieters **nie** der Demo-Anbieter an seiner Stelle. Eine vorab vereinbarte Ausweichroute (Routing-Dokument ÄV-R1, Abschnitt 6) ist im D1 und im MVP nicht enthalten; sie setzt einen Inhaberentscheid, einen eigenen ADR und die Änderung von SEC-006 voraus (OP-18-01). Bis dahin gilt Routing AR-01 ohne Ausnahme.
18. **R-18-18 Bewusste Redundanz statt Fallback.** Braucht ein Kunde Ausfallsicherheit, legt er einen zweiten Alias an. Der Client wechselt ihn ausdrücklich; der Wechsel ist im Request sichtbar und im Audit nachvollziehbar.
19. **R-18-19 Schutzschalter je Route.** Er zählt nur technische Fehler, nie Policy-Sperren, und öffnet nur die betroffene Route (`circuit_open`, 502). Er deaktiviert keine Route dauerhaft und aktiviert keine andere. Schwellen sind offen (OP-18-05).
20. **R-18-20 Fehlertext.** Statischer Katalogtext ohne Anbietertext, Header, Adresse oder Antwortteile (Port R-1). Der Client sieht Code, `request_id` und, falls API-ABW-02 angenommen wird, `provider_dispatched` als Hinweis auf mögliche Verrechnung.

### Demo-Anbieter und echte Anbieter im D1 (Charter §13)

21. **R-18-21 Standard.** Beim Start ist nur eine Route aktiv: Alias für den Demo-Anbieter, `adapter_type` `demo_offline`, `region_claim` `NONE`, `secret_ref` leer. Der Demo-Anbieter läuft im Gateway-Prozess, öffnet keine Netzwerkverbindung, antwortet deterministisch und gibt die empfangenen Platzhalter sichtbar zurück (D1-07, Abnahme 1). Er durchläuft dieselbe Pipeline inklusive Egress-Recheck, Audit und Antwortfilter. Die Oberfläche kennzeichnet ihn als «Demo-Anbieter (ohne Netzwerk)».
22. **R-18-22 Echte Anbieter standardmässig aus.** Die Adapter `openai`, `anthropic`, `google_gemini` sind im D1 nur nutzbar, wenn alle Bedingungen erfüllt sind: (a) Schlüssel des Kunden aus Umgebungsvariable oder Prozessspeicher, nie in SQLite, Logs oder Antworten (`release-d1-demo.md` A2); (b) Anbieterkonfiguration mit `approved_at` und `region_claim`, gesetzt vom Demo-Administrator mit der ausdrücklichen Bestätigung, dass Vertrag und Region geprüft sind (Selbstauskunft, keine Prüfung durch das Gateway); (c) Region in der zulässigen Liste (R-18-15); (d) Hinweis «nur synthetische Daten» in der Oberfläche; (e) grüne Tests für Audit-Start und -Abschluss, Egress-Allowlist und Schlüssel ohne Logausgabe (`phasentor-1-kriterien.md` ÄV-3).
23. **R-18-23 Gemini nur mit Spezifikation.** Der Adapter `google_gemini` wird erst gebaut, wenn eine Adapter-Spezifikation vorliegt (`phasentor-1-kriterien.md` A-4); sonst entfällt er im D1 (Streichreihenfolge `release-d1-demo.md` 11).
24. **R-18-24 Fake-Provider ist nicht der Demo-Anbieter.** Der Fake-Provider der Tests ist ein eigener Prozess hinter demselben Port mit eigenem Ziel und zählt jede Verbindung (Port-Regel 5). Es gibt keinen Testmodus in einem Adapter.

```mermaid
flowchart LR
  C["Client: model = Alias"] --> S{"Momentaufnahme: genau eine aktive, freigegebene Route?"}
  S -- nein --> X1["403 FORBIDDEN, MODEL_NOT_APPROVED"]
  S -- ja --> P["Detektion, Policy, Transformation, Egress-Recheck"]
  P --> K{"Klassen in data_class_limit, kein Widerruf?"}
  K -- nein --> X2["403 POLICY_BLOCKED oder 502 nicht gesendet"]
  K -- ja --> A["Adapter der Route: feste Adresse, Allowlist-Payload"]
  A --> F{"Fehler?"}
  F -- "not_sent, wiederholbar" --> R["höchstens 1 Wiederholung, gleiche Route"]
  R --> A
  F -- "sonst" --> X3["502 / 504, keine andere Route"]
  F -- nein --> O["Antwortfilter (ADR-017), Audit, Antwort"]
```

## Validierung

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| T07-R01 bis T07-R08 (Routing-Dokument 8.1) mit Fake-Provider und Verbindungszähler | jeweils Zähler 0, Auditereignis mit `reason_code`, keine Detektion bei E1 bis E8 | QA/Test Engineer | ROUTE-01, D1-08 | offen |
| T10-R01 bis T10-R03 (Routing-Dokument 8.2) | 504 bzw. 502, kein zweiter Anbieter angesprochen | QA/Test Engineer | ROUTE-01 | offen |
| Neu T10-R10: echter Adapter fällt aus, Demo-Anbieter ist aktiv | Fehler an den Client; Demo-Anbieter erhält keine Anfrage (R-18-17) | QA/Test Engineer | D1-07 | offen |
| Neu T10-R11: TLS-Fehler am Fake-Provider | genau 1 Verbindungsversuch, 502, Alarm (R-18-16) | Security Engineer | ROUTE-01 | offen |
| Neu T07-R09: Antwort meldet Region ≠ `region_claim` | Antwort nicht ausgeliefert, 502, Alarm, `provider_dispatched: true` (R-18-14) | Security Engineer | ROUTE-01 | offen |
| Konformitätstest je Adapter | Schlüsselmenge des Körpers = Feldliste; Header-Menge geschlossen; Gateway-Token und Client-Header erscheinen nicht am Fake-Provider; keine Redirects; `trust_env=False` | QA/Test Engineer | D1-07 | offen |
| `GET /v1/models` | nur Aliase nach R-18-07; kein `model_id`, Endpunkt oder Schlüssel im Körper | API-Designer | D1-08 | offen |
| Kanarien-Lecktest T08 (ADR-020) | Kanarienwert in Fehlerkörper, Header und `Location` des Fake-Providers erscheint in keiner Senke | Security Engineer | QA-01 | offen |
| Vertragstest gegen echte API | nach Freigabe, manuell, synthetischer Text; nie in CI | Software-Architekt | ROUTE-01 | offen |

Dieser ADR enthält keinen ausführbaren Code; eine Ausführung war nicht nötig. **Neubeurteilung**, wenn (a) der Inhaber eine vereinbarte Ausweichroute verlangt (OP-18-01), (b) die Zahl der Adapter den Wartungsaufwand nach Messung übersteigt, den das Team tragen kann, oder (c) ein Anbieter seine native Schnittstelle zugunsten einer anderen abkündigt.

## Konsequenzen

**Positiv:** Ein Router, eine Route je Alias, eine Region je Route: das Verhalten ist aus der Konfiguration vollständig vorhersagbar und ohne Netz testbar. Kein Zugriff fremder Bibliotheken auf Payload, Schlüssel oder Logs. Neue Anbieter erweitern nur `adapter_type`, nicht den Router.

**Negativ und Restrisiken:**

1. Verfügbarkeit einer Route ist die Verfügbarkeit des Anbieters; ohne Fallback steigt die Fehlerquote bei Anbieterstörungen (R-18-18 als bewusster Ausweg).
2. `region_claim` ist eine Angabe, keine technische Garantie (§08 «Ein Schweizer Gateway bedeutet nicht automatisch Schweizer Modellverarbeitung»).
3. Im D1 setzt der Demo-Administrator `approved_at` selbst; das ersetzt keine Prüfung nach §09 (GAP-PRV-13 in `datenschutz-design.md`).
4. Nach dem Versand gescheiterte Aufrufe (`unknown`, `sent`) können beim Anbieter abgerechnet sein; Client-Wiederholungen erzeugen weitere Aufrufe (§06).

**Auswirkungen auf Sicherheit und Datenschutz:**

1. **Allowlist-Payload:** Jeder Adapter baut die Payload Feld für Feld aus `ApprovedEgressPayload` neu (P-01, P-02, INV-CAN-06); kein Client-Feld, kein Client-Header, keine Mandanten- oder Request-Kennung geht an den Anbieter (P-08, INV-CAN-08).
2. **SSRF:** Schema, Host, Port und Pfad sind Konstanten je `adapter_type`; `endpoint_ref` wählt nur zwischen geprüften Einträgen (ÄV-02 des OpenAI-kompatiblen Adapters). Nur `https`, keine Redirects, `trust_env=False`, Egress-Allowlist je Host auf Netzwerkebene. Jeder neue Anbieter ist ein neuer Eintrag in der Egress-Allowlist mit Review. Schutz gegen DNS-Umlenkung zwischen Prüfung und Verbindung ist offen (OP-06 im OpenAI-kompatiblen Adapter).
3. **Schlüssel nie an den Client:** Anbieter-Schlüssel sind nur schreibbar, erscheinen weder in `GET /v1/models` noch in Control-Plane-Antworten, Fehlern, Logs, Audit oder der Oberfläche (S-05, INV-CAN-03). Keine Pass-through-Authorization: das Gateway-Token des Clients erreicht nie einen Anbieter (P-07).
4. **Keine Anbieterinhalte** in Fehlern, Logs, Metriken, Traces, Audit (Port R-1); der Körper einer Anbieter-Fehlerantwort wird nicht gelesen (Port ÄV-4).
5. **Neue Metadaten** für das Audit: `route_id`, `provider_config_id`, `adapter_type`, `region_claim`, `reason_code`, `send_state`; keine Texte. Übergabe an ADR-019.

**Betriebs- und Kostenfolgen** (keine Preise; Zahlen im internen Dokument, nicht im Repo):

1. **Wartung je Adapter:** Beobachtung von API-Versionen, Abkündigungen und Feldänderungen (Beispiel `max_tokens` → `max_completion_tokens`, `openai/adapter-spezifikation.md` ÄV-OAI-01), Konformitätstest je Adapter, Faktenblatt je Anbieter. Der Aufwand wächst linear mit der Zahl der Adapter; Grund für die Beschränkung auf vier im D1.
2. Jeder neue Anbieter braucht: Adapter, Faktenblatt, Prüfung nach §09, Egress-Eintrag, Schlüsselformat im Secret-Recognizer (`ai-provider-keys.md`), Runbook-Eintrag «Provider deaktivieren».
3. Kein Review-Aufwand für LiteLLM-Versionen; dafür eigener Code mit eigener Testpflicht.
4. Kennzahlen je Route: Fehler nach `reason_code`, Anteil `provider_dispatched: true` bei Fehlern, Schutzschalter-Öffnungen, Regionswidersprüche (Alarm).
5. Demo D1: Der Demo-Anbieter verursacht keine Anbieterkosten; echte Anbieter rechnen über den Vertrag des Kunden ab.

**Folgearbeiten:** Gemini-Adapter-Spezifikation; Konstanten-Register der Endpunkte; Felder aus ÄV-18-01/02 im Datenmodell und Fehlerkatalog; Testfälle T07-R09, T10-R10, T10-R11; Korrekturen aus dem Abschnitt «Widersprüche».

## Verträglichkeit mit anderen ADR

| ADR | Berührung | Verträglich, weil |
|---|---|---|
| ADR-001 Monolith | Ort der Adapter | Adapter in `gateway.adapters.providers`, verboten sind dort Persistenz und «Fallback auf andere Route oder Region»; deckungsgleich mit R-18-17. |
| ADR-014 Toolchain | Port im Gateway, `httpx` nur im Adapterpaket | Dieser ADR legt keine Port-Signatur fest; `ProviderPort.complete` oder dreigeteilter `ProviderAdapter` bleibt offen (W10). |
| ADR-016 Sprachen | keine | Sprache beeinflusst die Route nicht (R-18-04). |
| ADR-017 Antwortfilter | Antwortpfad | Filter arbeitet auf dem anbieterneutralen `CanonicalResponse`; keine Sperre des Filters und kein Fehler hier löst einen Wechsel von Anbieter, Modell oder Region aus. R-18-14 ist wie ADR-017 R-17-13 eine Sperre nach Versand mit `provider_dispatched: true`. |
| ADR-019 Beobachtbarkeit | Metadaten | Felder aus «Auswirkungen auf Sicherheit und Datenschutz» Punkt 5 und aus Port R-2 müssen in die Erlaubnisliste; Anbieterinhalte, Header und Adressen nie. ADR-019 lag bei Abfassung nicht vor; Abgleich bei dessen Annahme. |
| ADR-020 Testarchitektur | Fake-Provider, Kanarien | Fake-Provider mit Verbindungszähler, skriptbaren Fehlern (Timeout, 429, 5xx, TLS, Redirect, Toolcall, Regionsangabe) und Kanarien in Fehlerpfaden; T07- und T10-Fälle aus «Validierung» als Merge-Schranke für ROUTE-01 und D1-07. ADR-020 lag bei Abfassung nicht vor. |
| ADR-004, ADR-007 (geplant) | Freigabe, Schlüssel | Freigabe von Anbietern und Regionen sowie Ablage der Schlüssel liegen dort; dieser ADR setzt nur voraus, dass `approved_at`, `region_claim` und `secret_ref` existieren. |

## Widersprüche zu vorhandenen Konzeptdokumenten

| Nr. | Dokument, Stelle | Widerspruch | Auflösung durch diesen ADR |
|---|---|---|---|
| W1 | `architecture/architekturvalidierung.md` 11; `adr/ADR-014-python-toolchain-monorepo.md` W-2; `providers/anthropic/adapter-spezifikation.md` AV-1, OP-6 | Nummern kollidieren: dort ADR-011 bzw. ADR-012 = Provider-Anbindung, ADR-018 = Egress-Recheck, ADR-019 = Mehrturn; die Anthropic-Spezifikation verweist auf ADR-011 | Dieser ADR entscheidet Adapterzuschnitt und Routing. Der Integrator ordnet den Kandidaten «Egress-Recheck» und «Mehrturn» neue Nummern zu und korrigiert die Verweise (auch `ux-konzept.md`, `chat-ansicht.md` CHAT-R16). |
| W2 | Master §01 P05; `architekturvalidierung.md` AE-14, H7; `openai-kompatibler-adapter-spezifikation.md` 1 | ein OpenAI-kompatibler Adapter mit zwei Profilen gegenüber Charter §9/§13 | Änderungsvorschlag zu P05: ein Adapter je Wire-Format (Option A); der OpenAI-kompatible Adapter bleibt für P05 (extern, lokal) im MVP, nicht im D1. |
| W3 | `design/providers/routing-und-ausweichregeln.md` 6, ÄV-R1 | schlägt eine vereinbarte Ausweichroute vor | Nicht übernommen (R-18-17); stimmt mit dessen Empfehlung OP-R1 (c) überein. AR-02 bis AR-11 bleiben Vorbedingungen für einen späteren ADR. |
| W4 | `design/providers/port-provider-adapter-und-fehlerklassen.md` 5.2 | `tls_failed` einmal wiederholbar; `openai-kompatibler-adapter-spezifikation.md` FC-04 und Routing AR-08: keine Wiederholung | Keine Wiederholung (R-18-16); Port-Dokument anpassen. |
| W5 | `architecture/api-vertrag.md` API-ABW-30 (`demo_offline`) gegenüber `architecture/datenmodell-und-mandantentrennung.md` DDL (`demo_simulated`) | zwei Werte für denselben Adaptertyp | `demo_offline`, weil der Wert die Sicherheitseigenschaft (kein Netz) benennt; Datenmodell anpassen. |
| W6 | `openai-kompatibler-adapter-spezifikation.md` 2 (`provider_config_id`, `route_kind`, `allowed_data_classes`) | weicht von §05 (`provider_id`, `data_class_limit`) ab | Dieser ADR verwendet die Namen aus §05; Umbenennung nur mit Entscheid im Datenmodell (DAT-015). |
| W7 | `ux/screens/admin/anbieter-und-modellrouten.md` Feld 6 | Region als Freitext bis 64 Zeichen | Auswahl aus geschlossener Liste (R-18-11) mit deutschen Bezeichnungen; Hinweistext bleibt. |
| W8 | dasselbe Dokument, Anbieterliste | «Lokaler Inferenzserver» wählbar; lokale Generationsroute ist nicht im D1 (`architecture/README.md`) | Im D1 ausblenden; im MVP über `openai_compatible` (lokal). |
| W9 | `backlog/release-d1-demo.md` D1-07 | Gemini-Adapter im Umfang; Adapter-Spezifikation fehlt (nur `google-gemini/api-faktenblatt.md`) | R-18-23; `phasentor-1-kriterien.md` A-4 bleibt massgebend. |
| W10 | Port-Dokument ÄV-1 (`ProviderAdapter`, drei Methoden) gegenüber ADR-001, ADR-014, `architekturvalidierung.md` (`ProviderPort.complete`) | Name und Zuschnitt des Ports | Nicht Gegenstand dieses ADR; Entscheid im Architektur-Review zum Port (Port-Dokument O-4). |
| W11 | Verweise in `openai/` und `anthropic/adapter-spezifikation.md` auf `fehler-limits-wiederholungen.md` und `datenschutz-faktenblatt.md` | Dateien bei Abfassung (15.12.2026) nicht im Repository | Fehlerverhalten gilt nach diesem ADR und dem Port-Dokument; Regionsfakten je Anbieter vor Freigabe nachliefern. |

## Änderungsvorschläge

| ID | Inhalt | Begründung |
|---|---|---|
| ÄV-18-01 | `region_claim` um `NONE` erweitern, nur zulässig für `adapter_type = demo_offline` | Der Demo-Anbieter übermittelt nichts; jede Länderangabe wäre eine falsche Angabe |
| ÄV-18-02 | interner `reason_code` `region_mismatch` in Klasse `ProviderInvalidResponse` | R-18-14 braucht einen geschlossenen Wert; §06-Code bleibt 502 |
| ÄV-18-03 | P05 auf «ein Adapter je Wire-Format hinter einem Port» ändern | W2, Charter §9 |

## Quellen

1. Master-Spezifikation v0.2, Kapitel 01 bis 12 (Projektquelle).
2. Team-Charter, Abschnitte 5, 9, 13 (Projektquelle).
3. Interne Konzeptdokumente im Repository, wie im Text mit Pfad genannt; gelesen am 15.12.2026.
4. Aussagen zu LiteLLM (Versionen, OSV-Einträge, kompromittierte Releases, Konfigurationsumfang) übernommen aus `docs/architecture/tech-stack-und-lizenzen.md` Abschnitt 9 mit den dort genannten Quellen (Abruf 14.12.2026); in diesem ADR nicht erneut geprüft.
5. Aussagen zu den Kompatibilitätsschichten von Anthropic und Google übernommen aus `docs/providers/anthropic/adapter-spezifikation.md` (Q3, Abruf 14.12.2026) und `docs/providers/google-gemini/api-faktenblatt.md` (Q4, Abruf 15.12.2026); in diesem ADR nicht erneut geprüft.

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| OP-18-01 | Vereinbarte Ausweichroute (ÄV-R1) zulassen | (a) nie; (b) ab MVP nach Routing-Dokument 6; (c) erst nach Pilot mit eigenem ADR | (c); verlangt Inhaberentscheid, Änderung von SEC-006 und rechtliche Prüfung der Weisungskette (Routing OP-R5) |
| OP-18-02 | Wer setzt `approved_at` und `region_claim` | (a) Plattformbetrieb nach §09-Prüfung; (b) Tenant owner bei Kundenschlüssel mit Nachweis; (c) getrennt nach Schlüsselart | (c), festzuhalten in ADR-004 |
| OP-18-03 | Freigabe echter Anbieter für die Vorführung am Demo D1 | (a) nur Demo-Anbieter; (b) einzelne Anbieter mit Kundenschlüssel nach R-18-22 | Inhaberentscheid je Anbieter und Region; Team empfiehlt (a), (b) nur mit erfüllten Bedingungen |
| OP-18-04 | Anbietername und Region in `GET /v1/models` | (a) nur Alias (A-18-3); (b) zusätzliche, nicht geheime Anzeigefelder | (a) für D1; (b) im Review des API-Vertrags |
| OP-18-05 | Schwellen des Schutzschalters, Zeitlimits, Gesamtfrist | Messung mit Fake-Provider und erstem freigegebenem Anbieter | Startwerte aus `architekturvalidierung.md` 7.5 bis zur Messung |

## Auswirkungen auf das Backlog

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| ROUTE-01 | Router nach R-18-01 bis R-18-20, Widerrufsschalter, Schutzschalter je Route | API-01, DB-01, PRIV-02 | T07- und T10-Fälle aus «Validierung» grün |
| D1-07 | Demo-Anbieter `demo_offline` (Standard), Adapter OpenAI, Anthropic; Gemini nur nach Spezifikation | D1-02 | Konformitätstest je Adapter, T10-R10 grün |
| ROUTE (neu) | Gemini-Adapter-Spezifikation (A-4) | Faktenblatt Gemini | Spezifikation im Review angenommen |
| API-01 | `GET /v1/models` nach R-18-07; `region_mismatch` intern; Katalogtexte | – | Vertrag und Beispiele konsistent |
| DB-01 | `region_claim` geschlossene Liste mit `NONE`, `adapter_type` `demo_offline`, zulässige Regionen je Mandant | ÄV-18-01, ÄV-R2 | Migration und CHECK vorhanden |
| UI-01 | Region als Auswahl, «Lokaler Inferenzserver» im D1 ausgeblendet, Hinweis «nur synthetische Daten», leerer Verlauf bei Modellwechsel | API-01 | W7, W8 erledigt; CHAT-R16 umgesetzt |
| Dokumente | W1, W4, W5 korrigieren (Integrator) | Freigabe am Phasentor | Verweise und Werte stimmen mit diesem ADR überein |
