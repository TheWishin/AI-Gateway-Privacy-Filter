# Client-Beispiele: curl, Python und JavaScript

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 Persona Entwickler, §06 Data Plane und Fehlervertrag, §04 Auth und Schlüssel; P05, P06; T06, T10, T11

## 1. Zweck und Grundlage

Kurzanleitung für Entwickler, die eine eigene Anwendung an Gateway AI anbinden. Gezeigt werden `GET /v1/models`, `POST /v1/chat/completions` und `POST /api/v1/privacy/preview`, je in curl, Python und JavaScript, mit Auswertung der Antwort-Header und der Fehlerantwort. Nichts davon ist implementiert; die Schnipsel wurden nicht gegen einen Dienst ausgeführt (Prüfung siehe Abschnitt 8).

| Grundlage | Verwendung hier (nicht wiederholt) |
|---|---|
| `docs/architecture/api-vertrag.md` | 4.3 Antwort-Header, 4.4 Limits, 6.6 `Retry-After`, 6.7 Idempotenz und Retry-Hinweise, Messungen M3, M5, M6 |
| `packages/contracts/openapi/gateway-v1.yaml` | Schemas `ModelList`, `ChatCompletionRequest`, `PrivacyPreviewRequest`, `PrivacyPreviewResponse`, `ErrorResponse`, `ErrorDetails`. Gehört einem anderen Team und bleibt unverändert; Wünsche in Abschnitt 9. |
| `docs/design/api/fehlerkatalog.md` | Codes, Meldungstexte, Wiederholbarkeit |
| `docs/design/api/openai-kompatibilitaet.md` | Abschnitt 5: was Integratoren umstellen müssen |
| `docs/design/api/examples/client-quickstart.json` | Zehn Anfrage-Antwort-Paare `CQ-01` bis `CQ-10` zu dieser Anleitung |

Herkunftsangaben: `§nn` = Spezifikation, `V` = Vorschlag im OpenAPI-Entwurf (`error.details`, `privacy`, `route_kind`, `X-Should-Retry`; API-ABW-02, -08, -27, -09). Aussagen zum Verhalten der OpenAI-SDKs stützen sich auf M3, M5 und M6 aus `api-vertrag.md`; Methodennamen der SDKs sind «UNVERIFIZIERT (Modellwissen)» und vor der Veröffentlichung gegen die SDK-Dokumentation zu prüfen.

## 2. Was das Gateway schützt und was nicht

1. Geschützt ist nur Verkehr, der tatsächlich über das Gateway läuft (§01, §04 Grenzen). Direkte Aufrufe der Anbieter-API und die Web- oder Mobile-Chats der Anbieter laufen nicht über das Gateway (Charter 9).
2. Die Erkennung ist nicht lückenlos. Pseudonymisierter Text kann personenbezogen bleiben (§03, §04).
3. Die Schnittstelle ist begrenzt OpenAI-kompatibel, nicht vollständig (§06): nur `user`/`assistant`, nur Text als String, kein Streaming, keine Werkzeuge, `max_tokens` bis 2048, höchstens 30 Nachrichten, Body bis 64 KiB. Unbekannte Felder führen zu 400. Details: `openai-kompatibilitaet.md`.
4. Platzhalter wie `[PERSON_1]` bleiben in der Antwort; Originalwerte werden nicht wiederhergestellt (§03).
5. Das Gateway-Token gehört in serverseitigen Code, nie in Browser-Code oder Browser-Speicher (§04). Der Webchat nutzt die Session-Anmeldung, nicht diese Schnipsel.
6. Nur synthetische Testtexte senden, bis Datenschutz- und Security-Freigabe vorliegen (§10, Charter 13).

## 3. Konfiguration

| Variable | Beispielwert | Regel |
|---|---|---|
| `GATEWAY_BASE_URL` | `https://gateway.example.test` | Ohne abschliessenden Schrägstrich. Reservierte Beispieldomain; der echte Host ist je Installation verschieden. |
| `GATEWAY_TOKEN` | `<gateway-token>` | Gateway-Token aus der Verwaltung (API-Schlüssel), nie ein Schlüssel des Anbieters (§06). Nicht im Code, nicht im Repository, nicht in Logs. |

Pfade: Die Data Plane liegt unter `/v1`, die Vorschau unter `/api/v1`. Ein OpenAI-SDK erhält deshalb `GATEWAY_BASE_URL + "/v1"` als Basis-URL und kann die Vorschau nicht aufrufen; dafür dient ein einfacher HTTP-Aufruf.

## 4. Antwort-Header und Fehlerantwort auswerten

| Header | Vorkommen | Verwendung im Client |
|---|---|---|
| `X-Request-Id` | jede Antwort | Immer festhalten und bei Supportanfragen angeben. Gleich `error.request_id` und `id` der Completion. |
| `X-Privacy-Decision` | Data Plane, sobald ein Entscheid vorliegt | `allow`, `pseudonymize`, `redact`, `block`; der Person anzeigen, dass Text verändert wurde |
| `X-Policy-Version` | Data Plane, sobald die Policy geladen ist | Für Nachvollzug protokollieren (opake Kennung) |
| `Retry-After` | immer bei 429, optional bei 502/503 | Ganze Sekunden |
| `X-Should-Retry` | Fehler nach Anbieterversand; 429 mit Budget oder `Retry-After` über 60 s (V) | Bei `false` nie automatisch wiederholen |

Regeln für die Fehlerbehandlung:

1. Verzweigen nur über `error.code`, nie über `error.message` (`fehlerkatalog.md` 2). `error.message` ist ein fester deutscher Text und kann der Person angezeigt werden.
2. Der Client protokolliert höchstens Status, `error.code`, `details.reason` und `X-Request-Id`, nie Prompt oder Antworttext.
3. Automatisch wiederholt wird genau in zwei Fällen, höchstens einmal:

| Fall | Bedingung | Wartezeit |
|---|---|---|
| W1 | 429 `RATE_LIMITED`, kein `X-Should-Retry: false`, `Retry-After` ≤ 60 | `Retry-After` |
| W2 | 503 `PRIVACY_UNAVAILABLE` mit `details.provider_dispatched` = `false` | `Retry-After`, sonst 20 s (Annahme A-CB-01) |

4. Alle anderen Fehler werden nicht automatisch wiederholt. Nach 502 oder 504 kann die Anfrage bereits beim Anbieter sein; eine Wiederholung kann doppelt übermitteln und doppelt abrechnen (§06, `api-vertrag.md` 6.7).
5. **SDK-Wiederholungen abschalten:** `max_retries=0` (Python) bzw. `maxRetries: 0` (Node). Begründung: Die offiziellen SDKs wiederholen standardmässig zweimal bei 5xx (M5, M6) und bei Zeitüberschreitung des Clients. Das Gateway sendet `X-Should-Retry: false` zwar nach Anbieterversand (V), doch eine clientseitige Zeitüberschreitung erzeugt keine Antwort und damit keinen Header. Die Regeln W1 und W2 liegen dann im eigenen Code und sind prüfbar. curl wiederholt ohne `--retry` nicht.
6. Client-Timeout mindestens 120 s setzen (Annahme A-CB-02): lokale Prüfung (Ziel p95 ≤ 5 s, §08) plus Antwortzeit des Anbieters.

## 5. curl

Annahme: Bash, curl, `jq` für die Auswertung; der HTTP-Status kommt über `-w`. Antwortdateien enthalten transformierten Text und sind nach Gebrauch zu löschen.

```bash
export GATEWAY_BASE_URL="https://gateway.example.test"
export GATEWAY_TOKEN="<gateway-token>"   # aus Secret-Ablage laden, nicht in die Shell-History schreiben

# 1. Freigegebene Modell-Aliase (CQ-01)
curl -sS "$GATEWAY_BASE_URL/v1/models" \
  -H "Authorization: Bearer $GATEWAY_TOKEN" | jq -r '.data[].id'

# 2. Chat-Anfrage mit Header- und Fehlerauswertung (CQ-02, CQ-05 bis CQ-09)
tmp=$(mktemp -d)
status=$(curl -sS -o "$tmp/body.json" -D "$tmp/headers.txt" -w '%{http_code}' \
  -X POST "$GATEWAY_BASE_URL/v1/chat/completions" \
  -H "Authorization: Bearer $GATEWAY_TOKEN" \
  -H "Content-Type: application/json" \
  --data '{"model":"approved-general","messages":[{"role":"user","content":"Formuliere eine kurze Terminbestätigung an Lara Brunner, lara.brunner@example.test."}],"max_tokens":300}')
grep -i -E '^(x-request-id|x-privacy-decision|x-policy-version|retry-after|x-should-retry):' "$tmp/headers.txt"
if [ "$status" = "200" ]; then
  jq -r '.choices[0].message.content' "$tmp/body.json"
else
  jq -r '"\(.error.code) \(.error.details.reason // "-") \(.error.request_id)"' "$tmp/body.json"
fi
rm -rf "$tmp"

# 3. Vorschau ohne Anbieteraufruf (CQ-03, CQ-04)
curl -sS -X POST "$GATEWAY_BASE_URL/api/v1/privacy/preview" \
  -H "Authorization: Bearer $GATEWAY_TOKEN" \
  -H "Content-Type: application/json" \
  --data '{"model":"approved-general","text":"Bitte schreibe an Lara Brunner (lara.brunner@example.test), dass der Termin am Montag stattfindet."}' \
  | jq '{decision, category_counts, transformed_text}'
```

## 6. Python

### 6.1 Nur Standardbibliothek (alle drei Endpunkte)

```python
import json
import os
import time
import urllib.error
import urllib.request

BASE_URL = os.environ.get("GATEWAY_BASE_URL", "https://gateway.example.test").rstrip("/")
TOKEN = os.environ["GATEWAY_TOKEN"]
TIMEOUT_S = 120


class GatewayError(Exception):
    def __init__(self, status, headers, body):
        err = body.get("error", {}) if isinstance(body, dict) else {}
        self.status = status
        self.code = err.get("code", "UNKNOWN")
        self.message = err.get("message", "")
        self.details = err.get("details", {})
        self.request_id = headers.get("X-Request-Id") or err.get("request_id")
        self.retry_after = headers.get("Retry-After")
        self.should_retry = headers.get("X-Should-Retry")
        super().__init__(f"{status} {self.code} request_id={self.request_id}")


def _send(method, path, payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(BASE_URL + path, data=data, method=method)
    req.add_header("Authorization", f"Bearer {TOKEN}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
            return resp.status, resp.headers, json.load(resp)
    except urllib.error.HTTPError as exc:
        try:
            body = json.load(exc)
        except ValueError:
            body = {}
        raise GatewayError(exc.code, exc.headers, body) from None


def _retry_delay(err):
    """Rules W1 and W2: return seconds to wait, or None for no automatic retry."""
    if err.should_retry == "false":
        return None
    if err.code == "RATE_LIMITED" and err.retry_after and int(err.retry_after) <= 60:
        return int(err.retry_after)
    if err.code == "PRIVACY_UNAVAILABLE" and err.details.get("provider_dispatched") is False:
        return int(err.retry_after) if err.retry_after else 20
    return None


def call(method, path, payload=None):
    try:
        return _send(method, path, payload)
    except GatewayError as err:
        delay = _retry_delay(err)
        if delay is None:
            raise
        time.sleep(delay)
        return _send(method, path, payload)  # at most one retry


if __name__ == "__main__":
    _, _, models = call("GET", "/v1/models")
    print([m["id"] for m in models["data"]])

    try:
        _, headers, completion = call("POST", "/v1/chat/completions", {
            "model": "approved-general",
            "messages": [{"role": "user", "content": "Formuliere eine kurze Terminbestätigung "
                          "an Lara Brunner, lara.brunner@example.test."}],
            "max_tokens": 300,
        })
        print(headers.get("X-Request-Id"), headers.get("X-Privacy-Decision"), headers.get("X-Policy-Version"))
        print(completion["choices"][0]["message"]["content"])
    except GatewayError as err:
        print(err.status, err.code, err.details.get("reason"), err.request_id)
        print(err.message)  # fixed catalogue text, safe to show

    _, headers, preview = call("POST", "/api/v1/privacy/preview", {
        "model": "approved-general",
        "text": "Bitte schreibe an Lara Brunner (lara.brunner@example.test), dass der Termin am Montag stattfindet.",
    })
    print(preview["decision"], preview["category_counts"], preview.get("transformed_text", "(gesperrt)"))
```

### 6.2 OpenAI-SDK für Python (nur Data Plane)

Annahme: Paket `openai` 1.x; `with_raw_response`, `APIStatusError` und `response.headers` sind UNVERIFIZIERT (Modellwissen). Die Vorschau ruft man mit 6.1 auf.

```python
import os

import openai

client = openai.OpenAI(
    base_url=os.environ.get("GATEWAY_BASE_URL", "https://gateway.example.test").rstrip("/") + "/v1",
    api_key=os.environ["GATEWAY_TOKEN"],
    max_retries=0,  # rules W1/W2 live in our own code; SDK retries could double-bill after dispatch
    timeout=120.0,
)

print([m.id for m in client.models.list()])

try:
    raw = client.chat.completions.with_raw_response.create(
        model="approved-general",
        messages=[{"role": "user", "content": "Formuliere eine kurze Terminbestätigung an Lara Brunner, "
                   "lara.brunner@example.test."}],
        max_tokens=300,
    )
    print(raw.headers.get("x-request-id"), raw.headers.get("x-privacy-decision"))
    print(raw.parse().choices[0].message.content)
except openai.APIStatusError as exc:
    err = exc.response.json().get("error", {})
    print(exc.status_code, err.get("code"), err.get("details", {}).get("reason"),
          exc.response.headers.get("x-request-id"), exc.response.headers.get("retry-after"))
```

## 7. JavaScript (Node.js 18 oder neuer, ES-Modul)

### 7.1 Nur `fetch` (alle drei Endpunkte)

```javascript
const BASE_URL = (process.env.GATEWAY_BASE_URL ?? "https://gateway.example.test").replace(/\/+$/, "");
const TOKEN = process.env.GATEWAY_TOKEN;

async function send(method, path, payload) {
  const res = await fetch(BASE_URL + path, {
    method,
    headers: {
      Authorization: `Bearer ${TOKEN}`,
      ...(payload !== undefined && { "Content-Type": "application/json" }),
    },
    body: payload !== undefined ? JSON.stringify(payload) : undefined,
    signal: AbortSignal.timeout(120_000),
  });
  const body = await res.json().catch(() => ({}));
  const meta = {
    status: res.status,
    requestId: res.headers.get("x-request-id"),
    decision: res.headers.get("x-privacy-decision"),
    policyVersion: res.headers.get("x-policy-version"),
    retryAfter: res.headers.get("retry-after"),
    shouldRetry: res.headers.get("x-should-retry"),
  };
  if (!res.ok) {
    const err = new Error(`${res.status} ${body.error?.code ?? "UNKNOWN"}`);
    Object.assign(err, meta, { code: body.error?.code, message: body.error?.message, details: body.error?.details ?? {} });
    throw err;
  }
  return { ...meta, body };
}

function retryDelaySeconds(err) {
  // Rules W1 and W2; null means no automatic retry.
  if (err.shouldRetry === "false") return null;
  if (err.code === "RATE_LIMITED" && err.retryAfter && Number(err.retryAfter) <= 60) return Number(err.retryAfter);
  if (err.code === "PRIVACY_UNAVAILABLE" && err.details.provider_dispatched === false) {
    return err.retryAfter ? Number(err.retryAfter) : 20;
  }
  return null;
}

async function call(method, path, payload) {
  try {
    return await send(method, path, payload);
  } catch (err) {
    const delay = err.status ? retryDelaySeconds(err) : null; // no retry after client timeout
    if (delay === null) throw err;
    await new Promise((r) => setTimeout(r, delay * 1000));
    return send(method, path, payload); // at most one retry
  }
}

const models = await call("GET", "/v1/models");
console.log(models.body.data.map((m) => m.id));

try {
  const chat = await call("POST", "/v1/chat/completions", {
    model: "approved-general",
    messages: [{ role: "user", content: "Formuliere eine kurze Terminbestätigung an Lara Brunner, lara.brunner@example.test." }],
    max_tokens: 300,
  });
  console.log(chat.requestId, chat.decision, chat.policyVersion);
  console.log(chat.body.choices[0].message.content);
} catch (err) {
  console.log(err.status, err.code, err.details?.reason, err.requestId);
}

const preview = await call("POST", "/api/v1/privacy/preview", {
  model: "approved-general",
  text: "Bitte schreibe an Lara Brunner (lara.brunner@example.test), dass der Termin am Montag stattfindet.",
});
console.log(preview.body.decision, preview.body.category_counts, preview.body.transformed_text ?? "(gesperrt)");
```

### 7.2 OpenAI-SDK für Node (nur Data Plane)

Annahme: Paket `openai` 4.x oder neuer; `withResponse()`, `OpenAI.APIError`, `err.error` und `err.headers` sind UNVERIFIZIERT (Modellwissen).

```javascript
import OpenAI from "openai";

const client = new OpenAI({
  baseURL: (process.env.GATEWAY_BASE_URL ?? "https://gateway.example.test").replace(/\/+$/, "") + "/v1",
  apiKey: process.env.GATEWAY_TOKEN,
  maxRetries: 0, // rules W1/W2 live in our own code; SDK retries could double-bill after dispatch
  timeout: 120_000,
});

try {
  const { data, response } = await client.chat.completions
    .create({
      model: "approved-general",
      messages: [{ role: "user", content: "Formuliere eine kurze Terminbestätigung an Lara Brunner, lara.brunner@example.test." }],
      max_tokens: 300,
    })
    .withResponse();
  console.log(response.headers.get("x-request-id"), response.headers.get("x-privacy-decision"));
  console.log(data.choices[0].message.content);
} catch (err) {
  if (!(err instanceof OpenAI.APIError)) throw err;
  console.log(err.status, err.error?.code, err.error?.details?.reason, err.headers?.["x-request-id"]);
}
```

## 8. Prüfung

Ausgeführt am 15.12.2026 in der Arbeitsumgebung, ohne Netzwerkzugriff auf einen Dienst. Die Code-Blöcke wurden mit einem Wegwerfskript (nur Standardbibliothek) aus diesem Dokument gelesen und einzeln geprüft.

| Prüfung | Befehl | Ergebnis |
|---|---|---|
| JSON-Datei gültig | `python3 -m json.tool docs/design/api/examples/client-quickstart.json > /dev/null` | Exit 0, keine Meldung |
| Python 6.1 und 6.2 syntaktisch | `python3 -m py_compile <block>.py` je Block (Python 3.13.18) | 2 von 2 Blöcken ohne Fehler |
| Python zusätzlich | `ast.parse` je Block | 2 von 2 ohne Fehler |
| JavaScript 7.1 und 7.2 syntaktisch | `node --check <block>.mjs` (Node 22.23.5) | 2 von 2 ohne Fehler |
| Beispiele konsistent | Wegwerfskript: IDs eindeutig, `request_id` = `X-Request-Id`, Muster `^req_[A-Za-z0-9]{1,40}$`, gesperrte Vorschau ohne `transformed_text`, 429 mit `Retry-After`, E-Mail nur `example.test` | 10 Beispiele, alle Prüfungen erfüllt |

Nicht geprüft: Ausführung gegen ein Gateway (nicht implementiert); Validierung gegen die OpenAPI-Schemas (JSON-Schema-Validator wäre ein Fremdpaket); Verhalten der SDK-Methoden aus 6.2 und 7.2 (Pakete nicht installiert); curl-Block nur gelesen, nicht ausgeführt.

## 9. Änderungsvorschläge

Die OpenAPI-Datei wurde nicht verändert. Vorschläge an das zuständige Team:

1. **ÄV-CB-01 Server-Variable für die Basis-URL:** In `servers` eine Variable `{base_url}` mit Standard `https://gateway.example.test` aufnehmen. Begründung: Generierte Clients übernehmen die Basis-URL dann als Parameter statt als festen Wert.
2. **ÄV-CB-02 SDK-Basis-URL beschreiben:** In `info.description` festhalten, dass OpenAI-kompatible SDKs `Server + /v1` erhalten und die Vorschau unter `/api/v1` ausserhalb dieser Basis liegt. Begründung: häufige Fehlkonfiguration (Abschnitt 3).
3. **ÄV-CB-03 `Retry-After` bei 503 vor Versand verbindlich:** Bei 503 `PRIVACY_UNAVAILABLE` mit `provider_dispatched: false` den Header vorschreiben statt optional. Begründung: Regel W2 braucht sonst einen festen Ersatzwert (A-CB-01).
4. **ÄV-CB-04 `x-codeSamples` je Operation:** Auf diese Anleitung verweisen, statt Beispielcode in die YAML-Datei zu kopieren. Begründung: eine Quelle für Schnipsel, Prüfung bleibt hier.

## 10. Annahmen

| ID | Annahme |
|---|---|
| A-CB-01 | Ersatzwartezeit 20 s bei 503 ohne `Retry-After` |
| A-CB-02 | Client-Timeout 120 s; Wert bis zur Messung im Demo nicht belegt |
| A-CB-03 | Python 3.10 oder neuer, Node.js 18 oder neuer (globales `fetch`, `AbortSignal.timeout`) |
| A-CB-04 | `X-Request-Id` wird nur zu Supportzwecken gespeichert und enthält keine Inhalte |

## Offene Punkte

1. OP-CB-01: SDK-Methodennamen aus 6.2 und 7.2 gegen die aktuelle SDK-Dokumentation prüfen, bevor die Anleitung veröffentlicht wird (Tech Writer, vor Demo-Freigabe).
2. OP-CB-02: Entscheid über ÄV-CB-03; bis dahin gilt A-CB-01.
3. OP-CB-03: Schnipsel nach Umsetzung von D1 gegen das Demo-Gateway mit Demo-Anbieter ausführen und Ergebnis nachtragen (QA, Backlog API-05).
4. OP-CB-04: Ob Servicekonten den Scope `privacy:preview` erhalten, ist offen (`api-vertrag.md` OP-API-03); ohne Scope liefert 3. in 5., 6.1 und 7.1 den Code 403 `FORBIDDEN`.
