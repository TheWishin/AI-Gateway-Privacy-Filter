# Port ProviderAdapter und Fehlerklassen der Provider-Schicht

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §02 (Stack-Vorschlag, Request Lifecycle Schritte 6 und 7), §04 (SSRF, Auth und Schlüssel, Audit und Fehler), §06 (Fehlervertrag), T07, T08, T10; Charter H7 und §9

## 1. Zweck und Abgrenzung

Dieses Dokument legt den internen Vertrag `ProviderAdapter` fest und definiert die Fehlerklassen der Provider-Schicht samt Abbildung auf die öffentlichen Codes 502 `PROVIDER_ERROR` und 504 `PROVIDER_TIMEOUT`.

Nicht Teil dieses Dokuments:

| Thema | Ort |
|---|---|
| Felder von `CanonicalRequest` und `CanonicalResponse` | `kanonisches-anfrage-und-antwortmodell.md` (gleiches Verzeichnis) |
| Auswahl der Route, Ausweichrouten | Routing-Dokument des Teilbereichs |
| Werte für Zeitlimits, Schutzschalter, Zahl der Wiederholungen | Dokument zu Zeitlimits und Wiederholungen; Startwerte in `docs/architecture/architekturvalidierung.md` 7.5 |
| Ablage und Entschlüsselung der Anbieter-Schlüssel | Dokument zur Schlüsselverwaltung |
| Öffentlicher Fehlerkörper, Feld `details.provider_dispatched` | `docs/architecture/api-vertrag.md` |

Einordnung in den Ablauf: Der Adapter arbeitet ausschliesslich in Stufe L10 (Provider-Aufruf) und liefert das Eingangsmaterial für L11 (Antwortprüfung) gemäss `architekturvalidierung.md`.

## 2. Begriffe

| Begriff | Bedeutung |
|---|---|
| Router | Orchestrierung der Provider-Schicht. Löst die Route auf, holt den Schlüssel, ruft den Adapter auf, entscheidet über Wiederholung, schreibt Metriken und Audit. |
| Adapter | Übersetzer zwischen kanonischem Modell und dem Format genau eines Anbieter-Protokolls. Kennt HTTP, kennt keine Mandanten, keine Policy, keine Datenbank. |
| Sendezustand | Aussage des Adapters, ob Bytes der Anfrage den Prozess verlassen haben: `not_sent`, `unknown`, `sent`. |
| Antwortprüfung | Stufe L11: Output-Filter der Privacy Engine. Der Adapter prüft nur Form und Schema, nie den Inhalt. |

## 3. Port-Signatur (Entwurf)

Die folgende Skizze ist ein Entwurf zur Abstimmung, kein Produktcode. Sie verwendet nur die Python-Standardbibliothek. Die Typen `CanonicalRequest` und `CanonicalResponse` sind Platzhalter für das kanonische Modell. `ApprovedEgressPayload` und `EgressAuthorization` sind die typisierten Belege aus `architekturvalidierung.md` (INV-ARCH-01); der Adapter nimmt keinen unbelegten `CanonicalRequest` an.

```python
"""Design sketch of the ProviderAdapter port. Draft only, not production code."""
from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import ClassVar, Mapping, Protocol, runtime_checkable


class CanonicalRequest: ...   # defined in the canonical model document
class CanonicalResponse: ...  # defined in the canonical model document


@dataclass(frozen=True, slots=True)
class ApprovedEgressPayload:
    """Proof type, created only by the egress recheck (L8). Placeholder."""
    request_id: str
    request: CanonicalRequest = field(repr=False)


class SendState(enum.Enum):
    NOT_SENT = "not_sent"  # no request byte left the process
    UNKNOWN = "unknown"    # bytes may have left, no complete response
    SENT = "sent"          # provider answered with a status line


@dataclass(frozen=True, slots=True)
class ProviderTarget:
    """Resolved from provider_configs and model_routes. Never from client input."""
    adapter_type: str        # closed set, e.g. "openai_compatible"
    scheme: str              # "https"; "http" only for the private local profile
    host: str                # exact host name, e.g. "api.provider.example"
    port: int
    base_path: str           # fixed path prefix from configuration
    model_id: str            # provider model id from the route, not the alias
    static_headers: Mapping[str, str]  # fixed protocol headers, e.g. API version


@dataclass(frozen=True, slots=True)
class ProviderCredential:
    """Short-lived, held in memory for one call only."""
    secret: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class EgressAuthorization:
    """Proof from the egress gate (L9): egress.authorized was committed."""
    request_id: str  # must match OutboundRequest.request_id, see V3


@dataclass(frozen=True, slots=True)
class Deadline:
    connect_seconds: float
    total_seconds: float


@dataclass(frozen=True, slots=True)
class OutboundRequest:
    """Fully built wire request. Created by the adapter, sent unchanged."""
    request_id: str           # binding to the authorization, never transmitted
    method: str               # always "POST" in the MVP
    url: str                  # scheme://host:port/base_path/<fixed suffix>
    headers: Mapping[str, str] = field(repr=False)
    body: bytes = field(repr=False)


class ProviderError(Exception):
    """Base class. Carries enumerable values only, never free text."""
    send_state: ClassVar[SendState]
    retryable: ClassVar[bool] = False
    public_code: ClassVar[str] = "PROVIDER_ERROR"
    http_status: ClassVar[int] = 502

    def __init__(self, reason_code: str, upstream_status: int | None = None) -> None:
        if reason_code not in REASON_CODES:
            raise ValueError("unknown reason code")
        if upstream_status is not None and not 100 <= upstream_status <= 599:
            raise ValueError("invalid upstream status")
        super().__init__(reason_code)  # the only string is a closed enum value
        self.reason_code = reason_code
        self.upstream_status = upstream_status


REASON_CODES: frozenset[str] = frozenset()  # filled from the table in section 5


@runtime_checkable
class ProviderAdapter(Protocol):
    adapter_type: ClassVar[str]

    def build_request(
        self, payload: ApprovedEgressPayload, target: ProviderTarget,
        credential: ProviderCredential,
    ) -> OutboundRequest:
        """Pure function. No I/O, no logging, no clock, no randomness."""
        ...

    async def send(
        self, outbound: OutboundRequest, authorization: EgressAuthorization,
        deadline: Deadline,
    ) -> bytes:
        """Exactly one HTTP exchange. Returns the buffered 2xx body."""
        ...

    def parse_response(self, body: bytes) -> CanonicalResponse:
        """Pure function. Strict extraction of allowlisted fields only."""
        ...
```

Ausführung zur Kontrolle (14.12.2026, Python-Standardbibliothek, keine Fremdpakete): Der Codeblock wurde aus diesem Dokument extrahiert und mit `python3 -I` ausgeführt; zusätzlich wurde eine Attrappe gegen das Protokoll geprüft. Befehl und Ergebnis stehen in Abschnitt 9.

### 3.1 Vor- und Nachbedingungen

| Methode | Vorbedingungen | Nachbedingungen | Erlaubte Seiteneffekte |
|---|---|---|---|
| `build_request` | V1: `payload` ist eine `ApprovedEgressPayload` aus dem Egress-Recheck (L8); ihr `CanonicalRequest` enthält nur transformierten Text. V2: `target` stammt aus der versionierten Momentaufnahme von Route und Anbieterkonfiguration (§02 Schritt 3). | N1: Der Körper enthält nur Felder der Payload-Allowlist des Adapters. N2: `url` ist allein aus `target` gebildet; `request_id` stammt aus `payload`. N3: Gleiche Eingabe ergibt byteweise gleiche Ausgabe. N4: Fehler nur als `ProviderConfigError`. | keine |
| `send` | V3: `authorization` liegt vor und `authorization.request_id` ist gleich `outbound.request_id`; sonst wird keine Verbindung geöffnet. V4: `outbound` stammt unverändert aus `build_request`. V5: `deadline` lässt das Mindestbudget zu (Regel «nicht senden, was nicht mehr geprüft werden kann»). | N5: Rückgabe nur bei Status 2xx, JSON-Inhaltstyp, vollständig gepuffertem Körper und eingehaltener Grössengrenze. N6: Jeder andere Ausgang ist genau eine `ProviderError`-Unterklasse mit korrektem Sendezustand. N7: Höchstens ein HTTP-Austausch; keine Wiederholung, kein Redirect. | genau eine ausgehende Verbindung zum konfigurierten Host und Port (inklusive Namensauflösung), Belegung des Verbindungspools |
| `parse_response` | V6: `body` stammt aus `send` derselben Anfrage. | N8: Rückgabe ist ein gültiges kanonisches Antwortobjekt aus ausdrücklich entnommenen Feldern. N9: Jede Abweichung führt zu `ProviderInvalidResponse`. N10: Kein Teil von `body` gelangt in die Ausnahme. | keine |

Regeln zum Port:

1. Der Adapter schreibt selbst weder Log noch Audit noch Metrik. Er liefert ein Ergebnis oder wirft eine `ProviderError`. Alles Weitere erledigt der Router mit den Feldern aus Abschnitt 6.
2. Der Adapter hält keinen Zustand je Anfrage und keinen Schlüssel über den Aufruf hinaus. Der Verbindungspool ist der einzige langlebige Zustand.
3. Die Dreiteilung ist Absicht: `build_request` und `parse_response` sind ohne Netz prüfbar (Konformitätstests, T07, T08). `send` ist für alle Adapter eines Transporttyps dieselbe Implementierung.
4. Ein Verbindungstest (§07 Model Routes) ist kein eigener Portaufruf. Er läuft als gewöhnliche Anfrage mit festem synthetischem Text durch denselben Weg.
5. Der Fake Provider (§08, §12) wird über denselben Port mit einem eigenen `ProviderTarget` angesprochen. Es gibt keinen Testmodus im Adapter.

## 4. Pflichten jedes Adapters

| Nr. | Pflicht | Grundlage | Prüfung |
|---|---|---|---|
| P-01 | Die Payload wird Feld für Feld aus dem kanonischen Modell neu aufgebaut. Kein Kopieren, Zusammenführen oder Durchreichen von Client-Strukturen. | §02 Schritt 6, «kein blindes Forwarding» | Konformitätstest: Eingabe mit Zusatzattribut erzeugt identische Bytes |
| P-02 | Je Adapter gibt es eine geschlossene Liste ausgehender Felder. Ein Feld ausserhalb der Liste ist ein Testfehler. | §02 Schritt 6 | Vergleich der Schlüsselmenge des Körpers mit der Liste |
| P-03 | Streaming wird ausdrücklich abgeschaltet, sofern das Protokoll ein Feld dafür kennt. Keine Tools, keine Funktionen, genau eine Antwortvariante. | §02 Schritt 7, §06 Data Plane | Konformitätstest |
| P-04 | Die Modellkennung stammt aus `target.model_id`. Der öffentliche Aliasname verlässt das Gateway nicht. | §06 `GET /v1/models`, §05 `model_routes` | Konformitätstest |
| P-05 | Schema, Host, Port und Pfad stammen aus `ProviderTarget`. Kein Wert aus der Anfrage beeinflusst die Adresse. Extern nur `https`. | §02 Schritt 6, §04 SSRF | T07 |
| P-06 | Redirects werden nicht gefolgt. Jeder Status 3xx ist ein Fehler (`ProviderRedirect`). Der Wert von `Location` wird nicht gelesen. | §04 SSRF | T07 |
| P-07 | Die Authentisierung gegenüber dem Anbieter entsteht allein aus `ProviderCredential`. Der `Authorization`-Header des Clients wird nie weitergegeben. | §04 Auth und Schlüssel, §06 | Test: Gateway-Token erscheint nicht am Fake Provider |
| P-08 | Ausgehende Header bilden eine geschlossene Liste: Authentisierung, `Content-Type`, `Accept`, fester neutraler `User-Agent`, feste Protokoll-Header aus `target.static_headers`. Kein Client-Header, keine Mandanten- oder Benutzerkennung, keine `request_id` des Gateways (`OutboundRequest.request_id` dient nur der Bindung an die Freigabe). | §04 Audit und Fehler, §02 Trust Boundaries | Fake Provider prüft Header-Menge |
| P-09 | Keine Wiederholung im Adapter. Wiederholungen entscheidet der Router anhand von Abschnitt 5. | §06 Fehlervertrag | Fake Provider zählt Verbindungen |
| P-10 | Zeitlimits kommen aus `Deadline`. Ein Aufruf ohne Zeitlimit ist nicht möglich. | §08 «Hard limits und Timeouts» | Test mit hängendem Fake Provider (T10) |
| P-11 | Die Antwort wird mit Bytegrenze gelesen und vollständig gepuffert. Bei Überschreitung wird die Verbindung geschlossen. | §02 Schritt 7 | Test mit übergrosser Antwort |
| P-12 | `parse_response` entnimmt nur benannte Felder. Unbekannte Felder der Anbieterantwort werden verworfen und nie weitergegeben. Toolaufrufe, mehrere Antwortvarianten, unbekannter `finish_reason` oder ungültige Kodierung führen zu `ProviderInvalidResponse`; einen falschen Inhaltstyp erkennt bereits `send` (N5). | §03 Output, §02 Schritt 7 | T04, T10 |
| P-13 | TLS-Prüfung ist immer aktiv und nicht konfigurierbar abschaltbar. Proxy-Einstellungen aus der Prozessumgebung werden nicht ausgewertet. | §04 Auth und Schlüssel | Konfigurations- und Egress-Test |
| P-14 | Ausnahmen der HTTP-Bibliothek werden in eine `ProviderError` übersetzt und dabei nicht verkettet (`raise ... from None`), weil sie Adresse, Header oder Körper tragen können. | §04 Audit und Fehler | T08 mit Canary in Fehlerpfaden |
| P-15 | Kein Zwischenspeicher, keine Persistenz, keine Telemetrie, keine Anbieter-Bibliothek mit eigenem Netzverhalten. | Leitplanken 2 und 3, Charter H7 | Abhängigkeitsprüfung, Egress-Test |
| P-16 | `OutboundRequest`, `ProviderCredential` und Antwortkörper haben keine Textdarstellung mit Inhalt (`repr` unterdrückt). | §04 Audit und Fehler | T08 |

Annahme A1: Die HTTP-Bibliothek ist `httpx` (Charter H7). Geprüft am 14.12.2026: aktuelle Version 0.29.0 (https://pypi.org/pypi/httpx/json). Laut API-Referenz (https://www.python-httpx.org/api/) gelten die Standardwerte `follow_redirects=False`, `verify=True` und `trust_env=True`. Folgen:

1. `follow_redirects=False` und `verify=True` werden trotzdem ausdrücklich gesetzt, damit eine spätere Änderung des Standards nichts ändert.
2. `trust_env=False` ist Pflicht, sonst wertet der Client Proxy-Variablen der Prozessumgebung aus (P-13).
3. `httpx` kennt vier Zeitlimits je Vorgang: connect, read, write, pool (https://www.python-httpx.org/advanced/timeouts/). Ein Limit für den ganzen Austausch gibt es dort nicht. `Deadline.total_seconds` wird deshalb mit einer umschliessenden asyncio-Frist durchgesetzt; `connect_seconds` wird auf das connect-Limit abgebildet. Ob das connect-Limit den TLS-Handshake einschliesst, ist nicht belegt: UNVERIFIZIERT (Modellwissen). **D1 (synchroner Pfad, egress-providers-03):** Statt einer asyncio-Frist begrenzt das Transportmodul `gw_inference.transport` jede Netzoperation (Verbindungsaufbau, TLS-Handshake, Schreiben, jedes Lesen von Kopf und Body) auf die Restzeit bis zur Frist. Ein Schreibvorgang gilt als Ganzes: Über TLS begrenzt CPython den Handshake und einen ganzen SSL-Schreibvorgang mit einem Socket-Zeitlimit. Über unverschlüsseltes TCP (Ollama) setzt httpcore das Zeitlimit vor jedem Teil-`send()` neu; das Modul schreibt dort deshalb selbst mit `sendall`, das CPython ebenfalls als Ganzes begrenzt. Bei Überschreitung schliesst httpcore die Verbindung, `send` meldet `deadline_exceeded`, vor dem Versand `connect_timeout`. Mehr als vier 1xx-Zwischenantworten ergeben `response_unsupported`. Die Namensauflösung des Systems läuft mit eigenen Zeitlimits; die Frist wird direkt danach erneut geprüft.

Die Prüfung gegen die gepinnte Version gehört zum Konformitätstest.

Annahme A2: Die Bindung der Zieladresse an freigegebene Adressen (Schutz gegen DNS-Umlenkung auf interne Netze) liegt im Transport unterhalb des Adapters und in den Netzwerkregeln (§04 SSRF). Der Adapter sieht nur das Ergebnis `ProviderEgressDenied`.

## 5. Fehlerklassen

### 5.1 Bestimmung des Sendezustands

1. `not_sent` gilt nur, wenn der Fehler nachweislich in einer dieser Phasen entstand: Bau der Anfrage, Schlüsselbezug, Schutzschalter, Egress-Prüfung, Warten auf den Verbindungspool, Namensauflösung, TCP-Verbindungsaufbau, TLS-Handshake.
2. `sent` gilt, sobald eine Statuszeile des Anbieters empfangen wurde.
3. Alles dazwischen ist `unknown`. Das gilt auch für einen Schreibfehler auf einer wiederverwendeten Verbindung aus dem Pool.
4. Eine Ausnahme, die der Adapter keiner Phase zuordnen kann, ist `unknown`. Die Zuordnung zu `not_sent` ist eine geschlossene Positivliste; im Zweifel gilt der ungünstigere Zustand.

### 5.2 Tabelle

«Wiederholbar» meint die automatische Wiederholung durch das Gateway auf derselben Route. Sie ist nach §06 nur bei eindeutig nicht gesendeten Anfragen zulässig und auf höchstens einen weiteren Versuch innerhalb der Gesamtfrist begrenzt (`architekturvalidierung.md` F17).

| Klasse | Auslöser | Sendezustand | Wiederholbar | Öffentlicher Code | `reason_code` |
|---|---|---|---|---|---|
| `ProviderConfigError` | Route oder Konfiguration nicht nutzbar, Schlüssel nicht beziehbar, kanonische Anfrage für diesen Adapter nicht abbildbar | sicher nicht gesendet | nein | 502 `PROVIDER_ERROR` | `config_invalid`, `credential_unavailable`, `capability_unsupported` |
| `ProviderCircuitOpen` | Schutzschalter der Route offen | sicher nicht gesendet | nein | 502 `PROVIDER_ERROR` | `circuit_open` |
| `ProviderEgressDenied` | Ziel nicht freigegeben, Namensauflösung ergibt unzulässige Adresse | sicher nicht gesendet | nein | 502 `PROVIDER_ERROR` | `egress_denied` |
| `ProviderUnreachable` | Namensauflösung scheitert, Verbindung abgelehnt, TLS-Handshake oder Zertifikatsprüfung scheitert, Pool erschöpft | sicher nicht gesendet | ja, einmal; nicht bei `pool_exhausted` | 502 `PROVIDER_ERROR` | `dns_failed`, `connect_failed`, `tls_failed`, `pool_exhausted` |
| `ProviderConnectTimeout` | Zeitlimit für den Verbindungsaufbau überschritten | sicher nicht gesendet | ja, einmal | 504 `PROVIDER_TIMEOUT` | `connect_timeout` |
| `ProviderSendInterrupted` | Verbindung bricht beim oder nach dem Schreiben ab, bevor eine Statuszeile vorliegt | Zustand unklar | nein | 502 `PROVIDER_ERROR` | `connection_lost`, `unclassified` (Regel 7) |
| `ProviderTimeout` | Zeitlimit beim Schreiben oder Lesen, Gesamtfrist überschritten | Zustand unklar | nein | 504 `PROVIDER_TIMEOUT` | `read_timeout`, `deadline_exceeded` |
| `ProviderRedirect` | Status 3xx | gesendet | nein | 502 `PROVIDER_ERROR` | `redirect_refused` |
| `ProviderRejected` | Status 4xx ausser 429 | gesendet | nein | 502 `PROVIDER_ERROR` | `upstream_auth_failed` (401, 403), `upstream_rejected` (übrige) |
| `ProviderRateLimited` | Status 429 | gesendet | nein | 502 `PROVIDER_ERROR` | `upstream_rate_limited` |
| `ProviderUnavailable` | Status 5xx | gesendet | nein | 502 `PROVIDER_ERROR` | `upstream_unavailable` |
| `ProviderInvalidResponse` | Status 2xx, aber Körper zu gross, abgeschnitten, kein JSON, falscher Inhaltstyp, Schemafehler, Antwort ohne Text bei `stop` oder `length`, Toolaufruf, mehrere Antwortvarianten, unbekannter `finish_reason` | gesendet | nein | 502 `PROVIDER_ERROR` | `response_too_large`, `response_truncated`, `response_not_json`, `response_schema`, `response_unsupported` |

Regeln zur Tabelle:

1. Jede Klasse ist Unterklasse von `ProviderError`. `ProviderConnectTimeout` und `ProviderTimeout` gehören zur Familie `ProviderTimedOut`, alle übrigen zu `ProviderFailed` (`architekturvalidierung.md`, interne Fehlerhierarchie).
2. Der öffentliche Fehlerkörper enthält nach §06 nur Code, feste Meldung und `request_id`. `reason_code` bleibt intern. Das in `api-vertrag.md` vorgeschlagene Objekt `details` (API-ABW-02, nicht entschieden) erhält aus der Provider-Schicht nur zwei Werte: `details.reason` = `PROVIDER_RATE_LIMITED` aus `upstream_rate_limited` und `details.provider_dispatched`.
3. Zuordnung zum Auditstatus: `not_sent` ergibt `failed_pre_egress`, `unknown` und `sent` ergeben `failed_post_egress`. Zuordnung zu `details.provider_dispatched`: `false` nur bei `not_sent`.
4. Auf `unknown` und `sent` folgt keine automatische Wiederholung und keine Ausweichroute (§06, T10). Die Antwort an den Client weist über `details.provider_dispatched` auf eine mögliche Verrechnung hin.
5. Status 429 und 5xx werden nicht wiederholt, auch wenn Wiederholungen bei diesen Status in HTTP-Clients verbreitet sind: Der transformierte Text hat das Gateway bereits verlassen, und §06 erlaubt Wiederholungen nur für eindeutig nicht gesendete Anfragen.
6. `upstream_auth_failed` und `egress_denied` lösen zusätzlich einen Betriebsalarm aus (ungültiger Schlüssel beziehungsweise unerwarteter Egress, §08 Beobachtbarkeit).
7. Eine nicht zugeordnete Ausnahme aus dem Adapter wird vom Router zu `ProviderSendInterrupted` mit `reason_code` `unclassified` und löst einen Alarm aus. Sie gilt als Programmfehler (ÄV-5).
8. Ein Fehler des Output-Filters in L11 ist kein Fehler der Provider-Schicht (503 `PRIVACY_UNAVAILABLE`, `architekturvalidierung.md` F21).
9. Trennt der Client ab L10 die Verbindung, ist das kein Fehler der Provider-Schicht. Der Router bricht `send` ab, schreibt den Abschluss mit `aborted_post_egress` und liefert keine Antwort (`architekturvalidierung.md` 5.3, F24).
10. `pool_exhausted` wird nicht wiederholt: Ein voller Pool zeigt Last auf der Route an, eine Wiederholung würde sie verstärken (`architekturvalidierung.md` 7.6). Die Wartefrist auf den Pool ist intern und ergibt deshalb 502, nicht 504.

## 6. Keine Anbieterinhalte in Fehlern, Logs und Audit

Regel R-1: Fehlertexte, Antwortkörper, Header und Adressbestandteile des Anbieters gelangen in keinem Fall in eine Fehlerantwort, einen Logeintrag, eine Metrik, einen Trace oder ein Auditereignis. Das gilt auch gekürzt, kodiert oder als Hashwert (§04 Audit und Fehler, §06 Fehlervertrag, Leitplanke 3).

Regel R-2: Die Provider-Schicht gibt nach aussen ausschliesslich die folgenden Metadaten weiter. Was nicht in der Liste steht, ist verboten.

| Feld | Typ und Wertebereich | Log | Metrik | Audit | Bemerkung |
|---|---|---|---|---|---|
| `request_id` | vom Gateway erzeugt | ja | nein | ja | §04 Allowlist |
| `tenant_id` | intern | ja | nein | ja | §04 Allowlist |
| `route` | Aliasname oder Routen-ID | ja | ja | ja | §04 Allowlist |
| `adapter_type` | geschlossene Aufzählung | ja | ja | nein | |
| `error_class` | Klassenname aus 5.2 | ja | ja | nein | |
| `reason_code` | geschlossene Aufzählung aus 5.2 | ja | ja | ja | als Verfeinerung von `status` |
| `send_state` | `not_sent`, `unknown`, `sent` | ja | ja | ja | geht in `egress_state` ein |
| `upstream_status` | Ganzzahl 100 bis 599, sonst leer | ja | nur als Klasse (2xx bis 5xx) | nein | Zahl, kein Text |
| `attempt` | 1 oder 2 | ja | ja | nein | |
| `latency_ms` | Ganzzahl | ja | ja | ja | §04 Allowlist |
| `response_bytes` | Ganzzahl | ja | ja | nein | Grösse, kein Inhalt |
| `prompt_tokens`, `completion_tokens` | Ganzzahl mit Obergrenze, nur falls geliefert | nein | ja | ja | §04 «Tokens/Kosten sofern verfügbar» |

Annahme A3: `reason_code` und `send_state` im Audit sind eine Verfeinerung des Feldes `status` der Allowlist in §04 und keine neue Datenkategorie. Bestätigung im Audit-Feinkonzept nötig.

Technische Vorkehrungen, die R-1 durchsetzen:

1. `ProviderError` nimmt nur einen Wert aus der geschlossenen Liste `REASON_CODES` und eine optionale Ganzzahl an. Freitext wird beim Erzeugen abgewiesen. Stand D1: Zusätzlich trägt sie optional die Tokenzahlen (`usage`) einer gelesenen, aber verworfenen Antwort, weil der Anbieter sie verrechnet; nur Zahlen, nie Text.
2. Ausnahmen der HTTP-Bibliothek werden nicht verkettet (P-14). Der zentrale Fehlerhandler protokolliert für `ProviderError` keinen Stacktrace mit lokalen Variablen.
3. Automatische HTTP-Instrumentierung für den ausgehenden Client bleibt abgeschaltet oder wird auf die Felder aus R-2 beschränkt (§08 «Trace baggage/HTTP auto-instrumentation prüfen»).
4. Die Protokollstufe der HTTP-Bibliothek wird fest auf eine Stufe gesetzt, die weder Adressen noch Header ausgibt.
5. Der Körper einer Fehlerantwort des Anbieters wird nicht gelesen. Die Verbindung wird nach der Statuszeile und den Headern geschlossen.
6. Nachweis: T08 mit einem Canary-Wert im Fehlerkörper, in einem Antwort-Header und im `Location`-Header des Fake Providers. Der Wert darf in keiner Senke auftauchen.

## 7. Ablauf

```mermaid
sequenceDiagram
    autonumber
    participant R as Router
    participant S as Secret Store
    participant A as ProviderAdapter
    participant P as Anbieter (fester Endpunkt)
    participant F as Antwortprüfung (Output-Filter)

    Note over R: Policy, Egress-Recheck und Auditstart sind abgeschlossen
    R->>S: Schlüssel zur Route beziehen
    S-->>R: ProviderCredential (nur im Speicher)
    R->>A: build_request(ApprovedEgressPayload, ProviderTarget, Credential)
    A-->>R: OutboundRequest (Allowlist-Payload)
    R->>A: send(OutboundRequest, EgressAuthorization, Deadline)
    A->>P: POST an Host und Port aus der Konfiguration, ohne Redirect
    alt Fehler vor dem ersten Byte
        A-->>R: ProviderError, not_sent
        Note over R: höchstens ein weiterer Versuch, gleiche Route, innerhalb der Frist
    else Abbruch oder Zeitlimit nach Sendebeginn
        A-->>R: ProviderError, unknown
        Note over R: keine Wiederholung, keine Ausweichroute
    else Status 3xx, 4xx, 5xx
        P-->>A: Statuszeile (Körper wird nicht gelesen)
        A-->>R: ProviderError, sent
    else Status 2xx
        P-->>A: Antwort, gepuffert mit Bytegrenze
        A-->>R: Antwortkörper (bytes)
        R->>A: parse_response(bytes)
        A-->>R: CanonicalResponse oder ProviderInvalidResponse
        R->>F: CanonicalResponse zur Inhaltsprüfung
        F-->>R: freigegeben, redigiert oder gesperrt
    end
    Note over R: Auditabschluss mit Feldern aus Abschnitt 6, erst danach Antwort an den Client
```

## 8. Annahmen und Änderungsvorschläge

| ID | Art | Inhalt | Begründung |
|---|---|---|---|
| A1 | Annahme | HTTP-Bibliothek `httpx`, Schalter ausdrücklich gesetzt, Gesamtfrist über asyncio | Charter H7; Standardwerte am 14.12.2026 in der API-Referenz geprüft |
| A2 | Annahme | Adressbindung und Egress-Prüfung liegen unterhalb des Adapters | §04 SSRF nennt DNS- und Netzwerkregeln als eigene Kontrolle |
| A3 | Annahme | `reason_code` und `send_state` verfeinern `status` im Audit | §04 nennt `status` ohne Wertebereich |
| A4 | Annahme | `send_state` wird auf `egress_state` abgebildet: `not_sent` → `authorized`, `unknown` und `sent` → `attempted` | `egress_state` stammt aus `architekturvalidierung.md` und kennt drei Werte auf Ebene der ganzen Anfrage |
| ÄV-1 | Änderungsvorschlag | Der Port heisst `ProviderAdapter` und ist in drei Methoden geteilt. `architekturvalidierung.md` skizziert `ProviderPort.complete(...) -> ProviderRawResponse`. | Das Anbieterformat gehört vollständig in den Adapter. Bau und Auswertung werden ohne Netz prüfbar. Ein roher Antworttyp ausserhalb des Adapters erhöht das Risiko, dass Anbieterinhalt in Logs gerät. |
| ÄV-2 | Änderungsvorschlag | Der Port ist anbieterneutral. Master §01 P05 nennt zwei OpenAI-kompatible Adapter und führt weitere Anbieter unter P11 als «Later». | Charter §9 verlangt das Mehranbieter-Ziel. Der Vertrag bleibt gleich schmal; welche Adapter im MVP gebaut werden, entscheidet das Backlog. |
| ÄV-3 | Änderungsvorschlag | Ein Zeitlimit im Verbindungsaufbau ergibt 504 `PROVIDER_TIMEOUT` mit `not_sent`. `architekturvalidierung.md` F17 ordnet Verbindungsfehler vor Sendebeginn pauschal 502 zu, `api-vertrag.md` nennt für das Zeitlimit 504. | §06 kennt beide Codes ohne Abgrenzung. Zeitüberschreitung beim Anbieter bleibt für den Client einheitlich 504; der Sendezustand steht in `details.provider_dispatched` (`api-vertrag.md` sieht dort für diesen Fall bereits `false` vor). |
| ÄV-4 | Änderungsvorschlag | Der Körper einer Fehlerantwort des Anbieters wird nicht gelesen. | Geht über §06 «keine Provider-Fehlertexte» hinaus. Was nicht im Speicher liegt, kann nicht in einen Absturzbericht gelangen. Nachteil: weniger Diagnose bei Störungen. |
| ÄV-5 | Änderungsvorschlag | Eine nicht zugeordnete Ausnahme im Adapter ergibt 502 `PROVIDER_ERROR` mit `unknown`. `architekturvalidierung.md` F26 sieht für Programmfehler 500 `INTERNAL_ERROR` vor, einen Code ausserhalb von §06. | Im Adapter ist nach einem Programmfehler unklar, ob gesendet wurde. 502 mit `details.provider_dispatched = true` warnt den Client vor Doppelverrechnung; ob 500 eingeführt wird, entscheidet der API-Vertrag (O-4). |

## 9. Kontrolllauf der Skizze

Befehl (Arbeitsverzeichnis ausserhalb des Repositorys, Skript nicht im Repository abgelegt):

```text
python3 -I check_sketch.py docs/design/providers/port-provider-adapter-und-fehlerklassen.md
```

Das Skript entnimmt den ersten Python-Block dieses Dokuments, führt ihn aus und prüft die folgenden Aussagen. Ergebnis der Nachprüfung durch den Review am 14.12.2026 (Skizze in der überarbeiteten Fassung; Ausgabezeilen paarweise mit « / » zusammengefasst):

```text
python 3.13.18 / sketch_lines 106
ok protocol_methods ['build_request', 'parse_response', 'send']
ok dummy_adapter_satisfies_protocol True / ok incomplete_adapter_rejected True
ok free_text_rejected ValueError / ok invalid_status_rejected ValueError
ok credential_repr_hides_secret True / ok build_request_params ['payload', 'target', 'credential']
```

Für den Lauf belegt das Prüfskript die in der Skizze leere Liste `REASON_CODES` mit einem Beispielwert. Geprüft ist damit die Form der Skizze, nicht das Verhalten eines Adapters.

## 10. Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| O-1 | Öffentlicher Code bei `credential_unavailable` und `config_invalid`: Der Fehler liegt beim Gateway, nicht beim Anbieter. | (a) 502 `PROVIDER_ERROR` (b) 503 `SERVICE_UNAVAILABLE` (Vorschlag aus `api-vertrag.md`) | (a) für das MVP, weil §06 nur diese Codes verbindlich nennt; mit dem API-Vertrag abstimmen |
| O-2 | Kennung der Anfrage beim Anbieter für Supportfälle. Sie ist ein Header-Wert, und §04 schliesst Header aus. | (a) nicht erfassen (b) nach Formatprüfung als eigenes Auditfeld | (a) für das MVP; (b) nur mit Änderung der Allowlist in §04 |
| O-3 | Wartezeitangabe des Anbieters bei 429 an den Client weitergeben. | (a) nicht weitergeben (b) als begrenzte Ganzzahl in `Retry-After` | (a); §06 sieht `Retry-After` nur für eigene Limits vor |
| O-4 | ÄV-1, ÄV-3 und ÄV-5 berühren `architekturvalidierung.md` und `api-vertrag.md`. | Abgleich durch den Chefarchitekten | ein Architekturentscheid zur Fehlerabbildung der Provider-Schicht |
| O-5 | Standardwerte der HTTP-Bibliothek sind nur in der Dokumentation geprüft, nicht gegen eine gepinnte Version; Umfang des connect-Limits (TLS-Handshake) ist offen (A1). | Prüfung gegen die gepinnte Version | im Konformitätstest je Adapter fest verankern |
