# Log-Regeln, Erlaubnisliste der Log-Felder und Schwärzungsfilter

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 Leitplanken, §02 Request Lifecycle 1 und 8, §04 Audit und Fehler, §06 Fehlervertrag, §08 Local AI Deployment und Beobachtbarkeit, §10 T08/T19; INV-14, INV-15, INV-16; LP-01 bis LP-07, LP-10, LP-13

## 1. Zweck und Abgrenzung

Dieses Dokument legt fest, was Gateway, Control Plane und lokaler Inferenzdienst in Betriebslogs schreiben dürfen und wie das durchgesetzt wird. Es konkretisiert INV-14 und Abschnitt 11.3 der Infrastrukturplanung.

Nicht Gegenstand: Audit-Ereignisse in der Datenbank, Metrik-Katalog, Tracing-Attribute, Fehlerkatalog, Kanarien-Suite, Alarmregeln, Aufbewahrung. Diese liegen in den Nachbardokumenten unter `docs/design/observability/`. Betriebslogs sind kein Nachweisspeicher. Der Nachweis je Anfrage ist das Audit-Ereignis (§04).

Kennzeichnung: **Annahme** = nicht durch die Spezifikation festgelegt, hier gesetzt. **Änderungsvorschlag** = Abweichung oder Ergänzung zu einem bestehenden Dokument.

## 2. Grundsätze

1. **Erlaubnisliste vor Schwärzung.** Ein Log-Eintrag besteht nur aus Feldern der Tabelle in Abschnitt 4. Ein Feld, das dort nicht steht oder dessen Wert die Vorgabe verletzt, wird verworfen und gezählt. Es wird nicht geschwärzt weitergegeben.
2. **Kein Freitext.** Es gibt kein Meldungsfeld. Die Bedeutung eines Eintrags steht im Feld `event`, einem Wert aus einem geschlossenen Katalog (Abschnitt 5).
3. **Zwei unabhängige Linien.** Linie 1 ist die Erlaubnisliste im typisierten Event-Logger. Linie 2 ist der Schwärzungsfilter auf der fertig serialisierten Zeile (Abschnitt 7). Linie 2 unterstellt, dass Linie 1 einen Fehler hat.
4. **Im Zweifel keine Zeile.** Bei Filterfehler, Serialisierungsfehler oder unlesbarer Fremdzeile wird die Zeile verworfen. Eine ungefilterte Zeile wird nie geschrieben.
5. **Kein stiller Verlust.** Jedes verworfene Feld, jede verworfene Zeile und jeder Filterfehler erhöht einen Zähler (Abschnitt 8) und erzeugt ein inhaltsfreies Ersatzereignis.
6. **Logverlust sperrt keine Anfrage.** Ein Fehler im Log-Kanal führt nicht zum Abbruch der Anfrage. Massgeblich für fail closed ist das Audit (§04, T03, T14), nicht das Betriebslog. **Annahme.**

## 3. Kette und Position der Kontrollen

```mermaid
flowchart LR
  EV[Typisiertes Ereignis] --> AL[Linie 1: Erlaubnisliste]
  LIB[Bibliotheks-Logger] --> BR[Brücke: Meldung verwerfen]
  EXC[Exception-Hooks] --> BR
  BR --> AL
  AL --> SER[JSON-Serialisierung]
  SER --> SF[Linie 2: Schwärzungsfilter]
  SF --> OUT[Standardausgabe]
  ERR[Standardfehlerausgabe roh] --> RT[Container-Laufzeit]
  OUT --> RT
  EXT[Fremdquellen: Ingress, DB, Zähler, Inferenz] --> RT
  RT --> FW[Weiterleitung: Schwärzungsfilter, zweite Instanz]
  FW --> ST[(Log-Speicher)]
  AL -. Zähler .-> MET[Metriken]
  SF -. Zähler .-> MET
  FW -. Zähler .-> MET
```

Der Schreibkanal nimmt nur Objekte vom Typ `FilteredLine` an. Diesen Typ erzeugt ausschliesslich der Schwärzungsfilter. Ein Handler ohne Filter kann damit nicht schreiben (typgebundene Freigabe analog zum Egress-Pfad). **Annahme** zur Umsetzung; Entscheid mit SECX-02.

## 4. Erlaubnisliste der Log-Felder

Gilt für alle Dienste, die den Event-Logger nutzen, und als Zielschema für jede Fremdquelle nach der Weiterleitung. Format: eine JSON-Zeile je Ereignis, UTF-8, nur ASCII-Zeichen in der Ausgabe, höchstens 2048 Bytes.

| Nr. | Name | Typ | Max. Länge | Erlaubte Werte | Quelle |
|---|---|---|---|---|---|
| F01 | `ts` | string | 27 | RFC 3339, UTC, Mikrosekunden | Logger |
| F02 | `level` | enum | 8 | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` | Logger |
| F03 | `service` | enum | 16 | `gateway`, `control-plane`, `inference`, `ingress`, `db`, `counter`, `runtime`, `log-filter` | Konfiguration beim Start |
| F04 | `event` | enum | 64 | Werte des Ereigniskatalogs (Abschnitt 5) | Aufrufstelle im Code |
| F05 | `schema_version` | int | – | 1 bis 999 | Logger |
| F06 | `env` | enum | 8 | `local`, `ci`, `staging`, `prod` | Konfiguration beim Start |
| F07 | `version` | string | 32 | `^[0-9]+\.[0-9]+\.[0-9]+(-[a-z0-9.]{1,16})?$` | Build |
| F08 | `instance` | string | 16 | `^[a-f0-9]{8,16}$` (zufällige Kennung je Prozessstart, kein Hostname) | Logger |
| F09 | `request_id` | string | 36 | `^req_[A-Za-z0-9]{16,32}$` (serverseitig erzeugt, §06) | Middleware |
| F10 | `tenant_id` | string | 36 | UUID in Kleinschreibung; fehlt vor erfolgreicher Authentisierung | Serverseitiger Mandantenkontext |
| F11 | `route_template` | enum | 64 | registrierte Routen-Vorlagen (z. B. `/api/v1/keys/{id}`); sonst `unmatched` | Router |
| F12 | `method` | enum | 7 | `GET`, `POST`, `DELETE`, `PUT`, `PATCH`, `HEAD`, `OPTIONS`, `other` | Middleware |
| F13 | `status` | int | – | 100 bis 599 | Middleware |
| F14 | `duration_ms` | int | – | 0 bis 600000 | Middleware, Pipeline |
| F15 | `request_bytes` | int | – | 0 bis 1048576 | Middleware (Länge des Bodys, nicht der Body) |
| F16 | `phase` | enum | 16 | `auth`, `schema`, `policy_load`, `detect`, `transform`, `egress_check`, `provider`, `output`, `audit` | Pipeline |
| F17 | `decision` | enum | 12 | `block`, `redact`, `pseudonymize`, `allow` | Policy Engine |
| F18 | `policy_version` | int | – | 1 bis 9999999 | Policy-Momentaufnahme |
| F19 | `route_kind` | enum | 8 | `external`, `local` | Router |
| F20 | `adapter_type` | enum | 24 | Werte des Adapter-Registers | Router |
| F21 | `outcome` | enum | 16 | `ok`, `timeout`, `schema_error`, `truncated`, `unavailable`, `rejected`, `error` | Pipeline, Adapter |
| F22 | `error_code` | enum | 24 | Codes des Fehlerkatalogs (§06) | Fehlerhandler |
| F23 | `limit_kind` | enum | 16 | `body`, `tokens`, `messages`, `rate`, `budget`, `concurrency` | Limit-Prüfung |
| F24 | `exc_type` | string | 120 | `^[A-Za-z_][A-Za-z0-9_.]{0,119}$` (qualifizierter Klassenname) | Exception-Brücke |
| F25 | `exc_chain` | array of string | 5 Einträge | je Eintrag wie F24 | Exception-Brücke |
| F26 | `stack` | array of string | 20 Einträge, je 160 | `^[A-Za-z0-9_.]{1,100}:[A-Za-z0-9_<>]{1,50}:[0-9]{1,6}$` (Modul:Funktion:Zeile) | Exception-Brücke |
| F27 | `code_loc` | string | 160 | wie ein Eintrag von F26 | Aufrufstelle |
| F28 | `logger_name` | enum | 32 | Register bekannter Logger; sonst `other` | Brücke |
| F29 | `validation_error_count` | int | – | 0 bis 100 | Validierungshandler |
| F30 | `validation_error_types` | array of enum | 10 Einträge | Fehlertyp-Kennungen der gepinnten Pydantic-Version und eigene, im Code definierte Kennungen | Validierungshandler |
| F31 | `drop_reason` | enum | 24 | `unknown_field`, `type_mismatch`, `too_long`, `value_not_allowed`, `redaction_hit`, `filter_error`, `serialization_error`, `unparsed_foreign`, `line_too_long`, `sink_error` | Logger, Filter |
| F32 | `redaction_rule` | enum | 4 | `R01` bis `R10` (Abschnitt 7.2) | Filter |
| F33 | `source_event` | enum | 64 | wie F04; sonst `unknown` | Filter |
| F34 | `count` | int | – | 1 bis 1000000 (Sammelmeldungen) | Logger, Filter |

Regeln zur Liste:

- **E-1** Pflichtfelder jeder Zeile: F01 bis F06. Fehlt eines oder ist es ungültig, wird die Zeile verworfen (`drop_reason=serialization_error`).
- **E-2** Unbekanntes Feld wird verworfen und gezählt (`unknown_field`). Die übrige Zeile wird geschrieben. Der Feldname erscheint nirgends. Die Fundstelle ergibt sich aus `event` und `code_loc` des Ersatzereignisses `log.field_dropped`.
- **E-3** Bekanntes Feld mit falschem Typ, zu langem Wert oder Wert ausserhalb der Vorgabe wird verworfen und gezählt (`type_mismatch`, `too_long`, `value_not_allowed`). Es wird nicht gekürzt und nicht umgewandelt.
- **E-4** Enum-Werte werden gegen das Register geprüft, nicht gegen ein Muster. Ein nicht registrierter Wert ist `value_not_allowed`. Ausnahme sind die ausdrücklich genannten Auffangwerte (`unmatched`, `other`, `unknown`).
- **E-5** Verschachtelte Objekte sind nicht zulässig. Arrays nur in F25, F26, F30.
- **E-6** Erweiterung der Liste nur per Pull Request mit Security-Review (Review-Check C-05) und Erhöhung von `schema_version`.

Bewusst nicht auf der Liste: Akteur-Kennung, Token- und Kostenwerte, Kategorienzählung (alle nur im Audit bzw. in Nutzungsdaten), Client-IP und User-Agent (offen, siehe OP-1), Mandantenname, Modell-Alias, Policy-Name, Hostname. Ebenso gibt es kein Feld für eine Meldung, einen Exception-Text, einen Pfad oder eine Adresse. Das entspricht den verbotenen Feldern in Abschnitt 11.2 der Infrastrukturplanung.

## 5. Ereigniskatalog (Startumfang)

Namen sind stabil. Neue Ereignisse folgen Regel E-6.

| Ereignis | Stufe | Zusätzliche Felder (neben F01 bis F08) |
|---|---|---|
| `service.start`, `service.stop` | INFO | – |
| `service.selftest_failed` | CRITICAL | `code_loc` |
| `http.access` | INFO | F09 bis F15 |
| `http.validation_failed` | INFO | F09 bis F13, F29, F30 |
| `auth.rejected` | INFO | F09, F11, F13, F22 |
| `limit.rejected` | INFO | F09 bis F11, F13, F23 |
| `pipeline.phase_failed` | WARNING | F09, F10, F16, F21, F22 |
| `pipeline.decision` | INFO | F09, F10, F17 bis F19, F14 |
| `detector.call` | INFO | F09, F14, F21 |
| `provider.call` | INFO | F09, F10, F14, F19 bis F21 |
| `audit.write_failed` | ERROR | F09, F10, F16, F24 |
| `exception.unhandled` | ERROR | F09, F10, F11, F16, F24 bis F26 |
| `lib.log` | wie Quelle, mindestens WARNING | F28, F24, F27 |
| `log.field_dropped` | WARNING | F31, F33, F27, F34 |
| `log.line_dropped` | WARNING | F31, F32, F33, F34 |
| `log.filter_error` | ERROR | F31, F34 |
| `log.foreign_dropped` | WARNING | F31, F34 (Feld `service` nennt die Quelle) |

## 6. Log-Regeln

### 6.1 Log-Stufen

- **LR-01** Produktion und Staging: eigene Logger auf `INFO`, Wurzel-Logger auf `WARNING`, Bibliotheks-Logger nie unter `WARNING`.
- **LR-02** `DEBUG` ist nur in `local` und `ci` zulässig. Der Start-Selbsttest bricht ab, wenn in `staging` oder `prod` eine Stufe unter `INFO` konfiguriert ist oder eine Debug-Variable gesetzt ist (INV-16).
- **LR-03** Die Erlaubnisliste gilt auf jeder Stufe gleich. `DEBUG` schaltet keine zusätzlichen Felder frei. Es gibt keinen Schalter, der Erlaubnisliste oder Filter abschaltet.
- **LR-04** Eine Änderung der Log-Stufe zur Laufzeit ist nicht vorgesehen. **Annahme.**

### 6.2 Exceptions und Stacktraces

- **LR-05** Von einer Exception werden nur der qualifizierte Klassenname (`exc_type`), die Kette der Ursachen als Klassennamen (`exc_chain`) und die Rahmen (`stack`) geloggt. `str(exc)`, `repr(exc)` und `exc.args` werden nie gelesen.
- **LR-06** Ein Stack-Rahmen besteht aus Modul, Funktion und Zeilennummer. Keine lokalen Variablen, keine Quelltextzeile, kein Dateipfad. Höchstens 20 Rahmen, die innersten zuerst.
- **LR-07** `logger.exception()` und `exc_info=True` aus dem Standardmodul sind in eigenem Code per Lint-Regel verboten. Exceptions werden nur über die Exception-Brücke gemeldet.
- **LR-08** `sys.excepthook`, `sys.unraisablehook`, `threading.excepthook`, der Exception-Handler der asyncio-Schleife und `warnings.showwarning` werden beim Start auf die Brücke umgelenkt. Der Text einer Warnung wird verworfen; geloggt wird die Warnklasse als `exc_type`.
- **LR-09** Domänen-Exceptions tragen einen Code aus dem Fehlerkatalog und keine dynamische Meldung. Eine Lint-Regel verbietet f-Strings und Verkettungen in `raise` und in Log-Aufrufen (LP-03).

### 6.3 Validierungsfehler

- **LR-10** Von einem Pydantic-Fehler werden nur die Anzahl der Fehler und die Fehlertyp-Kennungen (`type`) geloggt. Verboten sind `loc`, `msg`, `input`, `ctx`, `url` sowie `str()` und `repr()` des Fehlers.
- **LR-11** Bei `pydantic.ValidationError` ruft der Handler ausschliesslich `errors(include_input=False, include_url=False, include_context=False)` auf und liest daraus nur `type`. `RequestValidationError` von FastAPI kennt diese Parameter nicht (`errors()` ohne Argumente, Einträge mit Eingabewert; Quelle: fastapi/exceptions.py im Repository fastapi/fastapi, abgerufen 15.12.2026); dort liest der Handler je Eintrag nur den Schlüssel `type` und nie `exc.body` (LP-01). Alle Modelle erben `hide_input_in_errors=True`, `extra="forbid"` und strict (LP-02).
- **LR-12** Bei ungültigem JSON wird weder der Body noch die Fehlerposition geloggt, nur `http.validation_failed` mit `validation_error_types=["json_invalid"]`.

Begründung für das Verbot von `loc` (am 15.12.2026 lokal ausgeführt, Pydantic 2.13.5, rein synthetische Eingabe; Modell `M` mit `extra='forbid'`, `strict=True`, `hide_input_in_errors=True`, Feld `a: int`):

```
python3 -I -c "… M.model_validate({'a':'SYNTH-WERT','zusatz_SYNTH':1}) …
  print(e.errors(include_input=False,include_url=False,include_context=False))
  print('SYNTH-WERT' in str(e), 'zusatz_SYNTH' in str(e))"
[{'type': 'int_type', 'loc': ('a',), 'msg': 'Input should be a valid integer'},
 {'type': 'extra_forbidden', 'loc': ('zusatz_SYNTH',), 'msg': 'Extra inputs are not permitted'}]
False True
```

Ergebnis: Der Eingabewert fehlt, aber `loc` und `str(e)` enthalten den vom Client gewählten Schlüsselnamen. Nachprüfung im Review (gleiche Version): `errors()` ohne Parameter enthält den Eingabewert trotz `hide_input_in_errors=True`; die Parameter in LR-11 sind daher Pflicht. Bei `extra="forbid"` kann ein Client darüber beliebigen Text in `loc` setzen. `hide_input_in_errors` allein genügt deshalb nicht. Die Prüfung ist eine Einzelbeobachtung, kein Test; sie wird als Fall in T-SEC-09 übernommen.

### 6.4 Access-Logs

- **LR-13** Das Access-Log des ASGI-Servers ist abgeschaltet (LP-04). Einziger Zugriffseintrag ist `http.access`.
- **LR-14** `http.access` enthält die Routen-Vorlage, nie den konkreten Pfad. Ein nicht zugeordneter Pfad wird `unmatched`.
- **LR-15** Vom Client gelieferte Kennungen zur Korrelation werden nicht übernommen. `request_id` erzeugt der Server (§06).
- **LR-16** Grössenangaben sind Längen in Bytes. Abgeleitete Werte des Inhalts (Prüfsummen, Hashes, Kürzungen) sind verboten.

### 6.5 Bibliotheks-Logger

- **LR-17** Alle Logger des Standardmoduls laufen über eine Brücke. Die Brücke verwirft Meldung, Argumente und Zusatzdaten und schreibt `lib.log` mit `logger_name`, Stufe, `code_loc` und, falls vorhanden, `exc_type`.
- **LR-18** `logger_name` stammt aus einem Register bekannter Logger. Unbekannte Namen werden `other`.
- **LR-19** Handler, die Bibliotheken selbst installieren, werden nach dem Start entfernt. Ein Selbsttest prüft, dass am Wurzel-Logger genau ein Handler hängt und kein Logger einen eigenen Handler trägt.
- **LR-20** `print()` sowie direkte Schreibzugriffe auf Standardausgabe und Standardfehlerausgabe sind in eigenem Code per Lint-Regel verboten.
- **LR-21** SQL-Logging bleibt aus (`echo=False`, `hide_parameters=True`, LP-07). Fehler des HTTP-Clients werden auf `outcome` und `error_code` abgebildet; Antwort-Bodys von Anbietern werden nicht gelesen, um sie zu loggen (LP-16).

### 6.6 Menge

- **LR-22** Wiederholte Ersatzereignisse (`log.*`) werden je Prozess und `drop_reason` auf höchstens eines pro Sekunde zusammengefasst; `count` trägt die Anzahl. Die Zähler in Abschnitt 8 zählen jedes Einzelereignis.

## 7. Schwärzungsfilter (zweite Linie)

### 7.1 Position und Arbeitsweise

- **SF-01** Instanz A läuft im Prozess, nach der Serialisierung und unmittelbar vor dem Schreiben. Instanz B läuft in der Weiterleitung, vor dem Log-Speicher, für alle Quellen einschliesslich Standardfehlerausgabe und Fremdquellen.
- **SF-02** Der Filter teilt keinen Code und kein Register mit der Erlaubnisliste. Seine Schlüsselliste wird beim Build aus Abschnitt 4 erzeugt und eingefroren.
- **SF-03** Einheit der Schwärzung ist die ganze Zeile. Bei einem Treffer wird die Zeile verworfen und durch `log.line_dropped` ersetzt. Ein Teil einer Zeichenkette wird nie ersetzt, weil der Rest weiterhin Inhalt tragen kann.
- **SF-04** Das Ersatzereignis nennt nur die Regelkennung (`redaction_rule`), das Ursprungsereignis, sofern es im Katalog steht, und eine Anzahl. Der getroffene Wert, seine Länge, seine Position und der Feldname werden nicht ausgegeben.
- **SF-05** Reihenfolge der Prüfung: Zeilenlänge, JSON-Parsen, Schlüssel, Positivformen, Negativmuster. Die erste verletzte Regel entscheidet.
- **SF-06** Eine Zeile, die kein gültiges JSON-Objekt ist, wird verworfen (`unparsed_foreign`). Das gilt auch für rohe Ausgaben auf der Standardfehlerausgabe.

### 7.2 Muster

Positivformen: Ein Zeichenkettenwert muss eine der Formen P1 Zeitstempel (nur Schlüssel `ts`), P2 UUID (nur `tenant_id`), P4 Kennung mit festem Format (nur `instance` und `request_id`, exaktes Muster aus Abschnitt 4) oder P3 Bezeichner (`^[A-Za-z0-9_.:<>/{}-]{1,160}$`, alle übrigen Schlüssel) haben. Die Negativmuster R04 bis R10 gelten zusätzlich für P3. P1, P2 und P4 sind davon ausgenommen, weil zufällige Kennungen sonst regelmässig R05 oder R08 auslösen würden (eine Kennung mit 16 Hex-Zeichen enthält im Mittel zehn Ziffern). Restrisiko: Ein Wert, den Linie 1 fälschlich in `request_id` schreibt und der das Muster erfüllt, passiert Linie 2.

| Regel | Trifft bei | Zielt auf |
|---|---|---|
| R01 | Zeile über 2048 Bytes oder Wert über 160 Zeichen | eingebetteter Text |
| R02 | Schlüssel nicht in der eingefrorenen Schlüsselliste, verschachteltes Objekt | Umgehung der Erlaubnisliste |
| R03 | Leerzeichen, Steuerzeichen oder Zeichen ausserhalb von P1 bis P3 | Freitext, Log-Injektion |
| R04 | Zeichen `@` | E-Mail-Form |
| R05 | neun oder mehr Ziffern in einem Bezeichner (Trennzeichen ignoriert) oder Zahl über 9999999 | Telefon-, AHV-, Karten- und Kontonummern-Form |
| R06 | zwei Buchstaben, zwei Ziffern, danach elf oder mehr alphanumerische Zeichen | IBAN-Form |
| R07 | Präfixe aus dem Regelkatalog des Secret-Scanners (§03), die Wörter für Bearer- und Basic-Schema, dreiteilige punktgetrennte Base64url-Form mit JWT-Kopf (erster Teil beginnt mit `eyJ`; Modulpfade wie `a.b.c` treffen damit nicht), PEM-Kopfzeile | Schlüssel und Tokens |
| R08 | 32 oder mehr zusammenhängende Zeichen aus dem Base64- oder Hex-Alphabet ohne Punkt, ausser P2 | zufällige Geheimnisse, Hashes |
| R09 | `%` mit zwei Hex-Zeichen, `?`, `=`, `&`, `://` | Adressen und Parameterlisten |
| R10 | festes Präfix der Kanarien-Suite (nur `ci` und `staging`) | Lecktest; Präfix gemäss Kanarien-Dokument |

Vorgaben an die Muster: lineare Laufzeit (keine verschachtelten Wiederholungen), Prüfung erst nach der Längenprüfung R01, keine Abhängigkeit von Sprache oder Mandant. Der Filter ist eine Formprüfung. Er erkennt keine Namen und keinen Fliesstext ohne Leerzeichen; dafür ist Linie 1 zuständig. Er ist kein Ersatz für die Privacy Engine.

### 7.3 Verhalten bei eigenem Fehler

- **SF-07** Jede Ausnahme im Filter führt dazu, dass die Zeile verworfen wird. Der Filter gibt nie die Eingabe zurück.
- **SF-08** Nach einem Filterfehler wird `log.filter_error` als vorab serialisierte Zeile geschrieben (`count=1`; die tatsächliche Anzahl trägt der Zähler). Sie ist bis auf den Zeitstempel konstant, wird beim Start als `FilteredLine` erzeugt und im Selbsttest SF-09 geprüft. Eingesetzt wird nur `ts` aus einer festen Formatierung der Systemzeit; sonst keine dynamische Verarbeitung. Schlägt auch das fehl, bleibt nur der Zähler.
- **SF-09** Start-Selbsttest: Der Filter muss je Regel eine synthetische Probe verwerfen und eine gültige Probe durchlassen. Schlägt das fehl, startet der Dienst nicht.
- **SF-10** Fehlt der Filter in der Kette, kann nicht geschrieben werden (Typ `FilteredLine`, Abschnitt 3). Ein Betrieb ohne Filter ist kein Konfigurationszustand.
- **SF-11** Fällt Instanz B aus, leitet die Weiterleitung nichts weiter. Die Zeilen bleiben im begrenzten Laufzeit-Log der Quelle und verfallen dort. Da Instanz B im Ausfall selbst nicht zählen kann, macht ein Totmann-Alarm auf ausbleibende Zeilen je `service` im Log-Speicher den Ausfall sichtbar (INFRA-10).
- **SF-12** Ein Treffer von Instanz A oder B in `prod` ist ein Fehler der ersten Linie und wird als Sicherheitsbefund behandelt, nicht als Normalbetrieb.

## 8. Sichtbarkeit: Zähler

Namen als Vorschlag; verbindlich ist der Metrik-Katalog. Labels nur aus Enums dieses Dokuments.

| Zähler | Labels | Erhöht bei |
|---|---|---|
| `gateway_log_events_total` | `service`, `level` | jeder geschriebenen Zeile |
| `gateway_log_fields_dropped_total` | `service`, `drop_reason` | E-2, E-3, E-4 |
| `gateway_log_lines_dropped_total` | `service`, `drop_reason` | E-1, SF-03, SF-06, Schreibfehler |
| `gateway_log_redaction_hits_total` | `service`, `redaction_rule`, `stage` (`inproc`, `forwarder`) | jedem Treffer R01 bis R10 |
| `gateway_log_filter_errors_total` | `service`, `stage` | SF-07 |

Erwartungswert in `prod` für die letzten vier Zähler ist null, ausgenommen `unparsed_foreign` bei Fremdquellen. Alarmschwellen legt das Dokument zu Alarmregeln fest. **Änderungsvorschlag:** diese fünf Zähler in den Metrik-Katalog (Infrastrukturplanung 11.2) aufnehmen.

## 9. Log-Quellen ausserhalb der Anwendung

Für diese Quellen gilt die Erlaubnisliste als Zielschema nach Instanz B. Vor Instanz B liegt die Ausgabe im Log der Container-Laufzeit. Deshalb muss jede Quelle so konfiguriert sein, dass sie selbst keinen Inhalt schreibt. Aussagen zum Verhalten der Produkte stützen sich auf die Quellen im Threat Model (LP-04, LP-07, LP-10, LP-13). Alles Weitere ist als offener Prüfpunkt geführt.

| Nr. | Quelle | Regel | Offener Prüfpunkt |
|---|---|---|---|
| Q-1 | Ingress / Reverse Proxy (Zugriffs- und Fehlerlog) | Zugriffslog als JSON mit genau den Pflichtfeldern F01 bis F06 (`service=ingress`, `event=http.access`) sowie F11 bis F15; F11 als statisch zugeordnete Routen-Vorlage, F09 und F10 fehlen. Kein Pfad, keine Parameter, keine Kopfzeilen, kein Body. Fehlerlog auf Stufe `error`; nicht parsebare Zeilen verwirft Instanz B. | Schreibt das gewählte Produkt bei Fehlern (zu grosser Body, ungültige Anfrage, Upstream-Fehler) die Anfragezeile ins Fehlerlog? Mit Kanarien-Anfrage je Fehlerart prüfen (T08). |
| Q-2 | WAF, falls eingesetzt | Kein Audit-Log mit Body oder Anfragezeile; nur Regelkennung und Zähler. | Ob eine WAF im MVP eingesetzt wird, ist offen (GAP-INF-04). |
| Q-3 | PostgreSQL (Server-Log) | `log_statement` höchstens `ddl`, `log_parameter_max_length=0`, `log_parameter_max_length_on_error=0` (LP-07), keine Dauer-Protokollierung von Statements; `log_error_verbosity=terse`, das laut Dokumentation DETAIL, HINT, QUERY und CONTEXT nicht loggt (postgresql.org/docs/current/runtime-config-logging.html, abgerufen 15.12.2026). **Annahme:** ausreichend gegen Zeilenwerte in DETAIL-Meldungen. | Verhalten von Erweiterungen zur Statement-Analyse und von Fehlermeldungen bei Constraint-Verletzungen (Ausgabe von Zeilenwerten): **UNVERIFIZIERT (Modellwissen)**; mit Kanarie in einem Namensfeld der Control Plane prüfen (T08). |
| Q-4 | Zählerdienst | Keine Befehlsprotokollierung; Schlüssel nur aus serverseitigen Kennungen (LP-08). | Ob Diagnosefunktionen des Dienstes Befehlsargumente festhalten: **UNVERIFIZIERT (Modellwissen)**; Schlüssel- und Log-Scan (T08). |
| Q-5 | Lokaler Inferenzdienst | Keine Prompt- und Antwort-Logs (§08). Umgebungsvariablen nur aus einer Erlaubnisliste, Debug-Variablen verhindern den Start (LP-13). Kann die Laufzeit das nicht zusichern, wird ihr Log-Treiber auf «keine Ausgabe» gestellt und der Dienst nur über Metriken beobachtet (Infrastrukturplanung 11.3). | Log-Verhalten der gewählten Laufzeit auf Standardstufe und bei Fehlern (Abbruch, Speichermangel, Überlänge, Modell laden): je Laufzeit mit Kanarien prüfen (T19). Für andere Laufzeiten als die im Threat Model geprüfte: **UNVERIFIZIERT**. |
| Q-6 | Inferenz-Adapter im Gateway | Nutzt den Event-Logger. `detector.call` enthält nur Dauer und `outcome`. Die Modellantwort wird auch bei Schemafehler nicht geloggt (§03). | Wirft der gewählte HTTP-Client bei Schemafehler oder Abbruch eine Exception, deren Meldung Teile der Antwort enthält? Durch LR-05 abgedeckt; mit Kanarie in der simulierten Modellantwort prüfen (T19). |
| Q-7 | Container-Laufzeit (Standardausgabe, Standardfehlerausgabe, Journal) | Log je Container nach Grösse und Alter begrenzt; kein Versand an Dritte; Zugriff nur für die Betriebsrolle. Rohe Zeilen der Standardfehlerausgabe erreichen den Log-Speicher nicht (SF-06). | Aufbewahrung im Laufzeit-Log vor Instanz B (Vorschlag: höchstens 24 Stunden, **Annahme**); Prüfung, dass ein provozierter Absturz mit Kanarie keinen Wert im Journal hinterlässt (T08 Absturzpfad). |
| Q-8 | Betriebssystem (Kernel-Meldungen, Absturzerfassung) | Keine Core-Dumps, keine Absturzmelder (LP-09). | Inhalt der Kernel-Meldung bei Speichermangel; Prüfung über T-SEC-24. |
| Q-9 | Web-Frontend-Server (statische Auslieferung) | Zugriffslog wie Q-1; keine Chat-Inhalte (SEC-098). | Abhängig vom Entscheid Frontend-Architektur (Charter H5). |
| Q-10 | Weiterleitung und Log-Speicher | Eigenes Log der Weiterleitung enthält keine abgelehnten Zeilen, nur Zähler. Kein externer Log-, Fehler- oder APM-Dienst (LP-12). | Produktwahl offen; Verhalten bei Parserfehler (Ausgabe der fehlerhaften Zeile im eigenen Log) vor Einsatz prüfen (T08). |

## 10. Abnahmekriterien

Jeder Negativfall hat eine Kontrollprobe (Teststrategie Grundsatz 3, QA-163): Ein gezielt gesetzter Wert muss vom Scanner in der Senke gefunden werden, sonst ist der Lauf ungültig. Alle Proben sind synthetisch.

| Nr. | Regel | Prüfung | Erwartung | Bezug |
|---|---|---|---|---|
| AK-01 | E-2 | Ereignis mit einem zusätzlichen Feld, dessen Wert eine Kanarie ist | Zeile ohne das Feld; `fields_dropped{unknown_field}` +1; `log.field_dropped` vorhanden; Kanarie und Feldname in keiner Senke | T08 |
| AK-02 | E-3, E-4 | je Feld F01 bis F34: falscher Typ, Überlänge, nicht registrierter Wert | Feld verworfen, passender Zähler +1, nie gekürzt geschrieben | T08 |
| AK-03 | E-1 | Ereignis ohne `event` | keine Zeile; `lines_dropped{serialization_error}` +1 | T08 |
| AK-04 | LR-01 bis LR-03 | Start mit Stufe `DEBUG` in `prod`; Lauf in `ci` mit `DEBUG` und Kanarien-Verkehr | Start bricht ab; in `ci` kein Feld ausserhalb der Liste | T-SEC-10, T08 |
| AK-05 | LR-05, LR-06 | Exception mit Kanarie in der Meldung und in einer lokalen Variable, je Pipeline-Stufe | `exception.unhandled` mit `exc_type` und `stack`; Kanarie in keiner Senke | T08 Absturzpfad, T-SEC-01 |
| AK-06 | LR-08 | unbehandelte Exception in einem Thread und in einer asyncio-Task; Warnung mit Kanarie im Text | je ein Ereignis über die Brücke; Standardfehlerausgabe ohne Kanarie im Log-Speicher | T08 |
| AK-07 | LR-07, LR-09, LR-20 | Lint-Lauf über ein Beispiel mit verbotenem Aufruf | Lint schlägt fehl | CI, INV-14 |
| AK-08 | LR-10 bis LR-12 | Body mit Kanarie als Wert, als Schlüsselname und in ungültigem JSON | nur Anzahl und Fehlertypen; Kanarie weder in Log noch in Antwort | T08, T-SEC-09 |
| AK-09 | LR-13 bis LR-15 | Anfrage mit Kanarie in Pfad, Parametern und einer Kopfzeile, auch auf nicht vorhandener Route | `http.access` mit Vorlage oder `unmatched`; Kanarie in keiner Senke einschliesslich Ingress | T08, T-SEC-08 |
| AK-10 | LR-17 bis LR-19 | Hilfslogger einer Bibliothek schreibt auf `WARNING` und `ERROR` eine Meldung mit Kanarie; Bibliothek installiert eigenen Handler | `lib.log` ohne Meldung; Selbsttest meldet den fremden Handler | T08 |
| AK-11 | SF-03, SF-04 | je Regel R01 bis R10 eine synthetische Zeile direkt in den Filter | Zeile verworfen; Ersatzereignis mit richtiger Regelkennung; `redaction_hits` +1; Probe nicht in der Ausgabe | T08 |
| AK-12 | SF-06 | rohe Textzeile mit Kanarie auf der Standardfehlerausgabe jedes Containers | nicht im Log-Speicher; `lines_dropped{unparsed_foreign}` +1 | T08, T19 |
| AK-13 | SF-07, SF-08 | Fehlerinjektion: Filter wirft bei jeder Zeile | keine Nutzzeile geschrieben; `filter_errors` steigt; konstante Zeile `log.filter_error` vorhanden; Anfrage wird regulär beantwortet | T08 |
| AK-14 | SF-09, SF-10 | Start mit defekter Regel; Versuch, eine Zeile am Filter vorbei zu schreiben | Start bricht ab; Schreibversuch scheitert an der Typprüfung (mypy und Laufzeit) | T-SEC-10 |
| AK-15 | SF-11 | Instanz B angehalten während Kanarien-Verkehr | Log-Speicher erhält keine Zeile; Zähler bzw. Alarm sichtbar | T08 |
| AK-16 | SF-02 | Vergleich Schlüsselliste des Filters mit Abschnitt 4 im Build | Abweichung lässt den Build scheitern | CI |
| AK-17 | Q-1, Q-3, Q-4, Q-7, Q-10 | Kanarien-Lauf über alle Verkehrspfade der Teststrategie (Erfolg, Sperre, 400, 413, 429, Fehler, Absturz); Scan der Laufzeit-Logs aller Container | null Funde; Kontrollprobe je Senke gefunden | T08 |
| AK-18 | Q-5, Q-6 | Kanarien-Läufe am Inferenzdienst: Erfolg, Timeout, Abbruch, Überlänge, Neustart, Modell laden und entladen | null Funde in Logs, Dateisystem, Metriken des Inferenzdienstes | T19 |
| AK-19 | Abschnitt 8 | nach AK-01 bis AK-15: Abfrage der Zähler | jeder Verlust ist als Zähler sichtbar; kein Fall mit Verlust und Zählerstand null | T08 |
| AK-20 | LR-04 | Suche im Code und in der Konfiguration nach einem Endpunkt oder Signal zur Stufenänderung | kein Treffer; Review-Check | T08 (Review) |
| AK-21 | LR-16 | Ereignis mit einem Hash- oder Prüfsummenwert der Eingabe im Feld `request_bytes` oder als Zusatzfeld | Feld verworfen (`type_mismatch` bzw. `unknown_field`); R08 trifft in Instanz A, falls Linie 1 umgangen wird | T08 |
| AK-22 | LR-21 | Datenbankfehler mit Kanarie als Parameter; Anbieter-Simulation liefert Fehler-Body mit Kanarie | Ereignisse nur mit `outcome` und `error_code`; Kanarie in keiner Senke | T08 |
| AK-23 | LR-22 | 1000 Ersatzereignisse gleicher Art in einer Sekunde | höchstens eine Zeile je `drop_reason` und Sekunde mit `count`; Zähler +1000 | T08 |
| AK-24 | SF-05 | Zeile, die gleichzeitig R01 und R04 verletzt | Ersatzereignis nennt R01 | T08 |
| AK-25 | SF-12 | Treffer in `prod` simuliert (Staging mit `env=prod`-Profil) | Alarm gemäss Alarmregeln ausgelöst; Runbook «Datenschutzvorfall» verlinkt | T08 |

Grenze der Aussage: Die Kriterien belegen die Abwesenheit nur für eingespeiste Pfade, registrierte Senken und gesuchte Kodierungen (Teststrategie Abschnitt 7).

## 11. Geltung im Demo-Schnitt D1

Der Demo-Schnitt (Charter Abschnitt 13) läuft als ein Prozess mit SQLite, ohne Ingress, Zählerdienst und Log-Speicher. **Annahme** zur Umsetzung:

1. Pflicht im Demo: Linie 1 (Abschnitt 4 und 5), LR-05 bis LR-17, LR-20, Instanz A des Filters mit SF-03, SF-04, SF-07, SF-08 und die Zähler aus Abschnitt 8 (im Health-Endpunkt als Zahlen lesbar).
2. Entfällt im Demo: Instanz B, Q-1 bis Q-4, Q-9, Q-10. SQLite schreibt kein eigenes Server-Log.
3. Q-5 gilt, sobald der lokale Klassifizierer über Ollama zugeschaltet ist.
4. Abnahme im Demo: AK-01, AK-05, AK-08, AK-09, AK-11, AK-13 und AK-19 als automatisierte Tests in der CI.

## 12. Auswirkungen auf das Backlog

| Ticket | Ergänzung |
|---|---|
| SECX-02 | Event-Logger mit Erlaubnisliste (Abschnitt 4), Brücke, Exception-Hooks, Typ `FilteredLine`, Lint-Regeln LR-07, LR-09, LR-20 |
| SECX-03 | Schwärzungsfilter Instanz A, Zähler aus Abschnitt 8 |
| INFRA-10 | Instanz B in der Weiterleitung, Konfiguration der Quellen Q-1 bis Q-10 |
| QA-01 | AK-01 bis AK-25 in den Testkatalog; D1-Teilmenge gemäss Abschnitt 11; Fall «Kanarie als Schlüsselname» in T-SEC-09 |

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Client-IP und User-Agent stehen nicht auf der Liste. Für die Aufklärung von Auth-Angriffen fehlen sie (GAP-INF-17). | (a) nirgends; (b) nur am Ingress, gekürzt, kurze Aufbewahrung; (c) als Feld im Betriebslog | (b), nach Datenschutzbewertung; rechtliche Prüfung erforderlich |
| OP-2 | Rohe Absturzausgaben des Interpreters auf der Standardfehlerausgabe gehen im Log-Speicher verloren (SF-06). | (a) verwerfen und nur zählen; (b) Parser, der nur Zeilen der Form Modul, Zeile, Funktion in F26 überführt | (a) für den MVP; (b) erst mit eigenem Kanarien-Nachweis |
| OP-3 | Produkt für Weiterleitung und Log-Speicher ist nicht gewählt; Instanz B hängt davon ab. | (a) eigener kleiner Filterprozess vor einem Standardprodukt; (b) Filter als Konfiguration des Produkts | (a), weil das Fehlerverhalten SF-07 dann in eigener Hand liegt |
| OP-4 | `tenant_id` im Betriebslog macht das Log mandantenbezogen. | (a) beibehalten (Infrastrukturplanung 11.1); (b) entfernen, Korrelation nur über `request_id` und Audit | (a); Zugriff auf den Log-Speicher nur für die Betriebsrolle |
| OP-5 | Formate von `request_id`, `policy_version` und `version` sind Annahmen. | Abgleich mit API-Vertrag und Datenmodell | vor Umsetzung von SECX-02 festlegen |
| OP-6 | Regel R05 und R08 können gültige Bezeichner treffen (lange Funktionsnamen, Zahlen in Modulnamen). | (a) Treffer als Befund behandeln und Code anpassen; (b) Schwellen lockern | (a); Fehltreffer-Rate im ersten Staging-Lauf messen |
| OP-7 | Verhalten der Fremdquellen Q-1, Q-3, Q-4, Q-5, Q-10 im Fehlerfall ist nicht verifiziert. | Prüfung je Produkt nach Produktwahl | Prüfpunkte aus Abschnitt 9 als Abnahmebedingung für INFRA-10 |
