# API-Schlüssel: Format, Prüfsumme und Speicherung als HMAC-Digest

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §04 «Auth und Schlüssel», §05 Tabelle `api_keys`, §06 Fehlervertrag, §10 T06/T08/T12; GAP-DATA-17; API-ABW-21; MK-01 bis MK-06

## 1. Zweck und Abgrenzung

Dieses Dokument legt das Textformat der Gateway-API-Schlüssel, die Prüfsumme, das HMAC-Verfahren, die Ablage und Versionierung des Peppers sowie den Prüfablauf je Anfrage fest. Es gilt für das MVP und für den Demo-Schnitt D1 (Charter §13, dort mit SQLite statt PostgreSQL).

Nicht Gegenstand: Scopes und Rechtematrix, Begrenzung von Anmeldeversuchen, Rotation aus Sicht der Oberfläche, Sitzungen. Der Mandantenkontext nach erfolgreicher Prüfung ist in `mandantenkontext-token-bis-datenbank.md` beschrieben; das Tabellenschema in `docs/architecture/datenmodell-und-mandantentrennung.md` (Abschnitte 5, 7, 10.1).

Ausgangslage aus den vorhandenen Konzepten:

| Quelle | Festlegung | Wird hier |
|---|---|---|
| API-ABW-21 | `gwk_<8 Zeichen>_<43 Zeichen base64url>`, Ablauf Pflicht, höchstens 365 Tage | erweitert (Umgebung, Prüfsumme, Base62), siehe ÄV-AK-02 |
| Datenmodell 5 | `prefix ~ '^[a-z2-7]{8}$'` UNIQUE, `digest bytea` 32 Byte, `pepper_version smallint` | übernommen; `prefix` ist die Schlüssel-ID |
| Datenmodell 10.1 | HMAC-SHA-256 über den gesamten Token, mehrere Pepper-Versionen parallel | übernommen und präzisiert |
| MK-Pfad A | Format und Prüfsumme vor dem Lookup, Platzhalter-Vergleich bei unbekanntem Präfix | übernommen, als Regeln P01 bis P14 |

## 2. Format

### 2.1 Grammatik (ABNF nach RFC 5234, `%s` für Gross-/Kleinschreibung nach RFC 7405)

```
api-key     = product "_" env "_" key-id "_" secret checksum
product     = %s"gwk"                         ; 3 Zeichen, fest
env         = %s"live" / %s"test" / %s"demo"  ; 4 Zeichen
key-id      = 8b32                            ; 8 Zeichen, öffentlich
secret      = 43b62                           ; 43 Zeichen, geheim
checksum    = 6b62                            ; 6 Zeichen, öffentlich berechenbar
b32         = %x61-7A / %x32-37               ; a-z, 2-7
b62         = DIGIT / %x41-5A / %x61-7A       ; 0-9, A-Z, a-z
```

Prüfausdruck (vollständig verankert): `^gwk_(live|test|demo)_[a-z2-7]{8}_[0-9A-Za-z]{49}$`

Umsetzungsregel: in Python mit `re.fullmatch` (oder `\Z` statt `$`) und ohne `re.IGNORECASE` prüfen. `$` lässt in Python ein abschliessendes `\n` zu (vom Prüfer nachgerechnet: `re.match` mit `$` akzeptiert Token plus `\n`); P03 fängt das zwar über die Länge ab, der Ausdruck soll aber für sich allein dicht sein.

### 2.2 Felder

| Nr. | Feld | Länge | Zeichensatz | Bedeutung | Persistiert |
|---|---|---|---|---|---|
| 1 | Produktpräfix `gwk` + `_` | 4 | fest | macht den Schlüssel für externe Secret-Scanner, den Secret-Scanner der Privacy Engine (§03, Klasse SECRET → BLOCK, etwa bei einem in einen Prompt kopierten Schlüssel) und den Schwärzungsfilter (Log-Regel R07) erkennbar | nein (konstant) |
| 2 | Umgebung + `_` | 5 | `live`, `test`, `demo` | `live` = Produktion, `test` = Staging, CI, Entwicklung, `demo` = Demo D1. Eine Instanz akzeptiert genau eine Kennung | nein (Instanzkonfiguration) |
| 3 | Schlüssel-ID + `_` | 9 | Base32 klein, `a-z2-7` | Suchschlüssel für den Lookup; darf angezeigt und protokolliert werden | ja, Spalte `prefix` |
| 4 | Zufallsteil | 43 | Base62 | das eigentliche Geheimnis | nein, nur im Digest |
| 5 | Prüfsumme | 6 | Base62 | CRC32 über die Zeichen 1 bis 61, siehe 2.4 | nein |
| | **Gesamt** | **67** | ASCII | | |

Anzeigeform in Oberfläche, Audit und Support: `gwk_<env>_<schlüssel-id>…` (Auslassungszeichen statt Zufallsteil). Beispiel: `gwk_demo_<schlüssel-id>…`. Ein vollständiger Schlüssel erscheint nie in Dokumenten, Tests oder Beispielen; Testvektoren setzen ihn erst zur Laufzeit aus `text_parts` zusammen (Charter §11).

### 2.3 Entropie (nachgerechnet)

| Teil | Rechnung | Bit |
|---|---|---|
| Zufallsteil, 43 Zeichen Base62, gleichverteilt | 43 · log2(62) = 43 · 5.9542 | **256.03** |
| Vergleich: 42 Zeichen | 42 · log2(62) | 250.08 (zu wenig) |
| Schlüssel-ID | 8 · 5 | 40 (öffentlich, zählt nicht) |
| Prüfsumme | deterministisch aus den übrigen Zeichen | 0 |

Nur der Zufallsteil zählt zur Entropie, weil Schlüssel-ID und Prüfsumme nicht geheim sind. 43 ist die kleinste Länge, die mit Base62 die Vorgabe «mindestens 256 Bit» (§04) erfüllt.

Erzeugungsregeln:

1. Jedes Zeichen des Zufallsteils wird einzeln und gleichverteilt aus dem CSPRNG des Betriebssystems gezogen (Python: `secrets.choice` über das 62-Zeichen-Alphabet). Verboten ist die Umrechnung von 32 Zufallsbytes per `% 62` oder per Base62-Kodierung ohne Ablehnungsverfahren, weil sie die Verteilung verzerrt oder die Länge variieren lässt.
2. Die Schlüssel-ID wird ebenso aus `a-z2-7` gezogen. Bei Verletzung der UNIQUE-Bedingung auf `prefix` würfelt der Server neu, höchstens dreimal, danach 503 `SERVICE_UNAVAILABLE` (Zusatzcode gemäss Vorschlag API-ABW-01, noch nicht in §06) und internes Ereignis. Bei 40 Bit und 10⁵ Schlüsseln liegt die Wahrscheinlichkeit einer Kollision je Neuausgabe bei etwa 10⁵ / 2⁴⁰ ≈ 9 · 10⁻⁸.

### 2.4 Prüfsumme

| Eigenschaft | Festlegung |
|---|---|
| Verfahren | CRC32 (IEEE 802.3, wie Python `zlib.crc32`) über die ASCII-Bytes der Zeichen 1 bis 61 (`gwk_` bis einschliesslich letztes Zeichen des Zufallsteils) |
| Kodierung | Base62, Alphabet in der Reihenfolge `0-9A-Za-z`, höchstwertige Stelle zuerst, links mit `0` auf 6 Zeichen aufgefüllt (62⁶ = 56 800 235 584 > 2³² = 4 294 967 296) |
| Zweck | Tippfehler und abgeschnittene Kopien vor jedem DB-Zugriff abweisen; Secret-Scannern eine Prüfung ohne Datenbank erlauben (weniger Fehlalarme) |
| Kein Zweck | Sicherheit. CRC32 ist öffentlich berechenbar und ersetzt weder Zufall noch HMAC |

Gängige Praxis (belegt): GitHub verwendet ein dreistelliges Präfix mit `_`, eine CRC32-Prüfsumme in den letzten 6 Stellen, Base62-kodiert mit führenden Nullen, und begründet `_` mit der Doppelklick-Auswahl und damit, dass `_` kein Base64-Zeichen ist [Q1]. GitHubs Partnerprogramm für Secret Scanning empfiehlt «A uniquely defined prefix», «High entropy random strings» und «A 32-bit checksum» sowie möglichst präzise Prüfausdrücke [Q2]. Unser Format folgt dieser Praxis; ob ein externer Scanner-Anbieter das Präfix `gwk_` aufnimmt, ist offen (OP-AK-04).

Nachgerechnet vom unabhängigen Prüfer am 15.12.2026 (Python-Standardbibliothek; wiedergegeben ist die Prüfsummenberechnung, die weiteren Ausgabezeilen stammen aus einer Schleife über alle Einzelzeichenersetzungen, der Entropierechnung und `re.fullmatch` im selben Skript):

```
import zlib, string
A = string.digits + string.ascii_uppercase + string.ascii_lowercase
def b62(n, w=6):
    s = ""
    while n: n, r = divmod(n, 62); s = A[r] + s
    return s.rjust(w, "0")
head = "gwk_demo_" + "a" * 8 + "_" + "0" * 43       # Zeichen 1 bis 61
print(len(head), b62(zlib.crc32(head.encode())))
```

```
$ python3 -I chk.py
61 37Ls92
Einzelzeichenersetzungen (Base62-Alphabet, ohne Ersetzung durch dasselbe Zeichen): 3724, unerkannt: 0
43*log2(62) = 256.0304; 42*log2(62) = 250.0762; 62^6 = 56800235584 > 2^32 = 4294967296
Gesamtlänge 67, re.fullmatch auf den Prüfausdruck: True
```

Testvektor PS-01 (offensichtlich unecht, nur in Teilen notiert): Zeichen 1 bis 18 = `gwk_demo_aaaaaaaa_`, Zeichen 19 bis 61 = 43-mal `0`, erwartete Prüfsumme `37Ls92`. Jede Ersetzung eines einzelnen Zeichens in den Zeichen 1 bis 61 durch ein anderes Base62-Zeichen (61 Stellen, 3724 Fälle; die frühere Angabe 3782 = 61 · 62 zählte die Ersetzung durch dasselbe Zeichen mit) ändert die Prüfsumme. Das entspricht der Eigenschaft von CRC32, Bündelfehler bis 32 Bit stets zu erkennen; eine Einzelzeichenersetzung ist ein Bündelfehler von höchstens 8 Bit.

## 3. Speicherung

### 3.1 Persistierte Felder (`api_keys`, ergänzt gemäss Datenmodell 5)

| Spalte | Inhalt | Lesbar für |
|---|---|---|
| `prefix` | Schlüssel-ID, 8 Zeichen, UNIQUE, CHECK `^[a-z2-7]{8}$` | `gw_authn_definer`, `gw_control_plane` |
| `digest` | `HMAC-SHA-256(pepper[pepper_version], api-key)`, 32 Byte | nur `gw_authn_definer` (in `authn.find_api_key`) |
| `pepper_version` | `smallint > 0` | `gw_authn_definer` |
| `expires_at` | Pflicht, höchstens `created_at + 365 Tage` (App-Prüfung) | alle Laufzeitrollen mit Zugriff |
| `revoked_at`, `revoked_by` | Widerruf, wirkt sofort | wie oben |

Nicht persistiert: Schlüsseltext, Zufallsteil, Prüfsumme, Umgebungskennung, Pepper.

### 3.2 HMAC-Verfahren

| Nr. | Regel | Begründung |
|---|---|---|
| H1 | Algorithmus HMAC-SHA-256 nach RFC 2104; Ergebnis 32 Byte | §04 verlangt HMAC mit Pepper; SHA-256 ist in Python (`hmac.digest`) und PostgreSQL verfügbar |
| H2 | Nachricht = alle 67 ASCII-Bytes des Schlüssels | bindet Digest an Schlüssel-ID und Umgebung; ein Zufallsteil von Schlüssel A mit der ID von Schlüssel B ergibt einen falschen Digest (MK-T06) |
| H3 | Kein langsames Passwort-Hashverfahren (bcrypt, Argon2) | bei 256 Bit Zufall ist Durchprobieren ohnehin aussichtslos; ein langsames Verfahren kostet je Anfrage Rechenzeit und öffnet einen DoS-Hebel |
| H4 | Vergleich ausschliesslich mit `hmac.compare_digest` | Python dokumentiert die Funktion als Vergleich «designed to prevent timing analysis by avoiding content-based short circuiting behaviour» [Q3]; beide Operanden sind immer 32 Byte |

Ehrliche Einordnung: Bei 256 Bit Zufall schützt der Digest auch ohne Pepper vor Rückrechnung. Der Pepper bewirkt zusätzlich, dass ein Abzug der Datenbank allein nicht einmal erlaubt, einen gefundenen Schlüssel (etwa aus einem Log eines Kunden) gegen die Tabelle zu prüfen. Er ist Pflicht nach §04 und wird entsprechend geschützt.

### 3.3 Pepper-Ablage

| Nr. | Regel |
|---|---|
| PE1 | Pepper = 32 Byte aus dem CSPRNG (gleich der Ausgabelänge L von SHA-256; RFC 2104 §3: «less than L bytes is strongly discouraged» [Q4]). |
| PE2 | Ablage im Secret Store der Umgebung (Track infra), je Version ein eigener Eintrag, Name nach Muster `gateway/<env>/api-key-pepper/v<n>`. Nie in Datenbank, Repository, Image, Compose-Datei, CI-Variablen der Feature-Branches oder Backups der Datenbank. |
| PE3 | Das Gateway liest beim Start alle aktiven Versionen und die Kennzahl `current_pepper_version` in den Arbeitsspeicher. Fehlt die aktuelle Version oder ist eine Version nicht 32 Byte lang, meldet `/health/ready` nicht bereit und es werden keine Schlüssel geprüft (fail closed). |
| PE4 | Lesezugriff auf die Pepper-Einträge hat nur die Laufzeitidentität des Gateways; Schreiben nur die Rotationsprozedur (Runbook «Schlüssel rotieren», §08). |
| PE5 | Option für später: HMAC im KMS mit nicht exportierbarem Schlüssel. AWS KMS bietet HMAC-Schlüssel mit `GenerateMac`/`VerifyMac`, deren Material KMS nicht unverschlüsselt verlässt und die keine automatische Rotation unterstützen [Q5]. Nachteil: ein KMS-Aufruf je Anfrage (Latenz, Abhängigkeit, Kosten). Im MVP nicht vorgesehen; Entscheid in ADR-007. |
| PE6 | Demo D1: Pepper aus einer Datei ausserhalb des Repositorys oder einer Umgebungsvariable, beim ersten Start erzeugt, wenn nicht vorhanden; Umgebungskennung `demo`. Annahme: genügt, weil das Demo nur synthetische Daten verarbeitet und nicht produktiv betrieben wird. |

### 3.4 Pepper-Versionierung und Rotation ohne Schlüsselneuausgabe

Ein Digest lässt sich ohne Klartext nicht auf einen neuen Pepper umrechnen. Bei jeder erfolgreichen Prüfung liegt der Klartext aber im Speicher. Daraus folgt eine schrittweise Umstellung:

| Nr. | Regel |
|---|---|
| RO1 | Neue Schlüssel erhalten immer `current_pepper_version`. |
| RO2 | Rotation startet mit dem Anlegen von Version n+1 im Secret Store und dem Umschalten von `current_pepper_version` auf n+1. Version n bleibt geladen. |
| RO3 | Nachziehen beim Gebrauch: Wird ein Schlüssel mit Version < current erfolgreich geprüft, berechnet das Gateway den Digest mit der aktuellen Version und schreibt ihn über `authn.rehash_api_key(key_id, old_digest, new_digest, new_version)` zurück. Die Funktion aktualisiert nur, wenn `digest = old_digest` (Vergleich-und-Tausch). Ein Fehler beim Zurückschreiben bricht die Anfrage nicht ab und wird als technisches Ereignis gezählt (ÄV-AK-01). |
| RO4 | Version n wird entfernt, sobald kein nicht widerrufener, nicht abgelaufener Schlüssel sie mehr nutzt. Spätester Termin: höchste `expires_at` der Version n, also höchstens 365 Tage nach RO2. |
| RO5 | Erzwungene Umstellung (z. B. Verdacht auf Abfluss des Peppers): Frist festlegen; nach Fristablauf wird Version n entfernt. Nur Schlüssel, die in der Frist nicht benutzt wurden, werden dadurch ungültig und müssen neu ausgestellt werden. Das Runbook listet sie vorher über `pepper_version` und `last_used_on` auf (nur Schlüssel-IDs). |
| RO6 | Schlüssel mit einer nicht mehr geladenen Version gelten als ungültig (401, internes Ereignis `pepper_retired`). |
| RO7 | Jeder Rotationsschritt erzeugt ein Plattformereignis mit Versionsnummern, nie mit Pepper-Werten. |

Damit ist die Rotation des Peppers für aktiv genutzte Schlüssel ohne Neuausgabe möglich. Die Rotation der Schlüssel selbst (neuer Schlüssel, Überlappung, Widerruf) ist davon unabhängig und gehört zur Verwaltung der Dienstkonten.

## 4. Prüfablauf je Anfrage

Die Prüfung läuft vor dem Lesen des Bodys (MK-Pfad A, Festlegung 1). Jede Ablehnung ergibt dieselbe Antwort nach 4.2.

| Nr. | Regel | DB-Zugriff |
|---|---|---|
| P01 | Genau ein `Authorization`-Header; Gesamtlänge des Headers höchstens 256 Byte, sonst Ablehnung ohne weiteres Parsen. Gleichzeitig vorhandenes Sitzungs-Cookie → Ablehnung (MK-06). | nein |
| P02 | Schema `Bearer` (Gross-/Kleinschreibung egal), genau ein Leerzeichen, danach der Token ohne weitere Zeichen (kein abschliessendes Leerzeichen, kein Zeilenumbruch). | nein |
| P03 | Token besteht nur aus ASCII und ist genau 67 Zeichen lang. | nein |
| P04 | Token passt auf den Prüfausdruck aus 2.1. Ein fremdes Präfix (anderer Anbieter, Provider-Schlüssel) wird hier abgewiesen und nie an einen Anbieter weitergereicht (§04 «Keine Pass-through-Authorization»). | nein |
| P05 | Umgebungskennung = Kennung der Instanz. | nein |
| P06 | Prüfsumme über Zeichen 1 bis 61 neu berechnen und mit Zeichen 62 bis 67 vergleichen (gewöhnlicher Vergleich genügt, der Wert ist öffentlich). | nein |
| P07 | Lookup `authn.find_api_key(prefix = Schlüssel-ID)` über den Pool `auth`. Höchstens eine Zeile (UNIQUE). | ja, ein Punkt-Lookup |
| P08 | Keine Zeile: HMAC mit `current_pepper_version` über den Token berechnen und mit einem beim Start zufällig erzeugten 32-Byte-Platzhalter vergleichen; Ergebnis verwerfen; ablehnen. | – |
| P09 | Zeile mit nicht geladener `pepper_version`: wie P08 (Platzhalter-Vergleich), ablehnen, Grund `pepper_retired`. | – |
| P10 | HMAC mit `pepper[pepper_version]` über alle 67 Byte berechnen, mit `hmac.compare_digest` gegen `digest` vergleichen. | – |
| P11 | Erst nach dem Vergleich `usable` auswerten (widerrufen, abgelaufen mit `expires_at <= now()`, Dienstkonto oder Mandant nicht aktiv). Vergleich falsch oder `usable = false` → ablehnen. | – |
| P12 | Erfolg: `tenant_id` gilt als geprüft (MK-01), unveränderlicher Kontext an die Route; Scope-Prüfung danach (403 ist kein Thema dieses Dokuments). | – |
| P13 | Bei Erfolg und alter Pepper-Version: RO3. `last_used_on` in `tenant_tx(ctx)` (MK-Pfad A, Festlegung 5). | ja, danach |
| P14 | Kein Zwischenspeicher für Prüfergebnisse; Widerruf wirkt ab der nächsten Anfrage (Datenmodell 10.1). | – |

Zeitverhalten: P01 bis P06 sind ohne DB-Zugriff schneller als P07 ff. Das verrät nur, dass der Token formal falsch ist; das kann jeder selbst prüfen, weil Format und Prüfsumme öffentlich sind. P08 und P09 gleichen die Fälle «Schlüssel-ID unbekannt» und «Digest falsch» bis auf die Laufzeit des Index-Lookups an. Ein Restunterschied (Treffer gegenüber Fehlgriff im Index) bleibt messbar; er verrät höchstens die Existenz einer Schlüssel-ID, die ohnehin nicht geheim ist.

### 4.1 Interne Gründe (nur im Sicherheitsereignis, nie in der Antwort)

`header_invalid`, `format_invalid`, `env_mismatch`, `checksum_invalid`, `key_unknown`, `pepper_retired`, `digest_mismatch`, `revoked`, `expired`, `principal_inactive`, `ambiguous_credentials`. Das Ereignis enthält höchstens Schlüssel-ID (nur ab P07, sonst leer), Grund, request_id und Zeit.

### 4.2 Fehlervertrag 401 (§06, Fehlerkatalog 4.2)

| Element | Wert für alle Gründe aus 4.1 |
|---|---|
| Status | 401 |
| Body | `{"error":{"code":"UNAUTHENTICATED","message":"Die Anmeldung fehlt oder ist nicht mehr gültig. Die Anfrage wurde nicht verarbeitet. Melden Sie sich neu an oder verwenden Sie ein gültiges Gateway-Token.","request_id":"req_…"}}` |
| Header | `WWW-Authenticate: Bearer`, `X-Request-Id`, `Cache-Control: no-store` |
| Nicht enthalten | Grund, Schlüssel-ID, Hinweis auf Ablauf oder Widerruf, `error`-Attribut im Header |

Die Antwort folgt dem API-Vertrag (Zeile 76: «ohne Fehlerdetails»). RFC 6750 §3.1 sieht bei einem vorgelegten, aber ungültigen Token das Attribut `error="invalid_token"` [Q6]; wir verzichten darauf, damit «fehlend» und «ungültig» nicht unterscheidbar sind. Annahme: Clients brauchen die Unterscheidung nicht, weil die Handlung in beiden Fällen gleich ist (gültigen Schlüssel verwenden).

## 5. Geheimhaltung in Logs, Traces, Fehlern und Audit

| Nr. | Regel | Nachweis |
|---|---|---|
| G1 | Schlüsseltext, Zufallsteil, Prüfsumme, Digest und Pepper erscheinen nie in Logs, Traces, Metriken, Fehlermeldungen, Ausnahmen, Audit, Admin-Ereignissen, Supportwerkzeugen oder Crash-Ausgaben. | AK-T20 (T08) |
| G2 | Zulässig sind nur `api_key_id` (UUID) und die Schlüssel-ID (8 Zeichen, Feld `api_key_prefix`), ab P07. Die Erlaubnisliste der Log-Felder (F01 bis F34 in `log-regeln-und-schwaerzungsfilter.md`) enthält derzeit keines der beiden Felder; bis zur Aufnahme (ÄV-AK-04) erscheinen sie nur im Sicherheitsereignis und im Audit, nicht im Betriebslog. | Log-Allowlist |
| G3 | Der Header `Authorization` steht auf der Sperrliste der Log- und Trace-Instrumentierung; Auto-Instrumentierung von HTTP-Headern ist aus (§08). | AK-T20 |
| G4 | Ausnahmen im Prüfpfad werden mit festem Text ohne Argumente protokolliert (`str(exc)` und `repr` des Tokens sind verboten). Pydantic- oder Parser-Fehler mit Eingabewert werden nicht weitergereicht. | Review-Checkliste |
| G5 | Pepper-Objekte haben eine `__repr__`-Ausgabe ohne Inhalt (z. B. `Pepper(v=3)`). | Unit-Test |
| G6 | Der Klartext wird bei Erstellung genau einmal in `ApiKeyCreated` ausgeliefert, mit `Cache-Control: no-store`; nicht im Admin-Ereignis `api_key.created`. | AK-T19 |
| G7 | Der Schwärzungsfilter (Log-Regel R07) erkennt `gwk_` mit vollständiger Länge als Schlüssel; das ist die zweite Verteidigungslinie, nicht der Ersatz für G1 bis G4. | Kanarientest |

## 6. Testmatrix (Bezug T06, ergänzend T05, T08, T12)

Alle Schlüssel in Tests werden zur Laufzeit aus Teilen zusammengesetzt; Pepper und Platzhalter sind Testwerte. «Kein Provideraufruf» wird am Fake Provider geprüft.

| ID | Fall | Erwartung | Regel | Spec |
|---|---|---|---|---|
| AK-T01 | gültiger Schlüssel, aktuelle Pepper-Version | 200, Kontext mit richtigem Mandanten | P01–P12 | T06 |
| AK-T02 | gültiger Schlüssel, alte, noch geladene Pepper-Version | 200; danach `pepper_version` = aktuell, Digest neu; zweite Anfrage 200 | RO3, P13 | T12 |
| AK-T03 | Pepper-Version entfernt | 401, Grund `pepper_retired`, kein DB-Schreibzugriff | RO6, P09 | T06 |
| AK-T04 | ein Zeichen im Zufallsteil geändert, Prüfsumme nicht angepasst | 401 `checksum_invalid`, kein Lookup (DB-Zähler 0) | P06 | T06 |
| AK-T05 | Zufallsteil geändert und Prüfsumme passend neu berechnet | 401 `digest_mismatch` | P10 | T06 |
| AK-T06 | Länge 66 und 68 | 401 `format_invalid`, kein Lookup | P03 | T06 |
| AK-T07 | fremdes Präfix in voller Länge (anderer Anbieter, Provider-Schlüsselformat) | 401, kein Lookup, kein Provideraufruf | P04 | T06, T07 |
| AK-T08 | Schlüssel mit `test` an Instanz `live` | 401 `env_mismatch` | P05 | T06 |
| AK-T09 | Schlüssel-ID mit Grossbuchstaben oder Ziffer 1/8/9/0 | 401 `format_invalid` | P04 | T06 |
| AK-T10 | `-` oder `_` im Zufallsteil (Base64url-Zeichen) | 401 `format_invalid` | P04 | T06 |
| AK-T11 | gültige Prüfsumme, unbekannte Schlüssel-ID | 401 `key_unknown`; Platzhalter-Vergleich ausgeführt | P08 | T06 |
| AK-T12 | widerrufener Schlüssel (Widerruf eine Anfrage vorher) | 401 `revoked`, sofort | P11, P14 | T06 |
| AK-T13 | `expires_at` = jetzt (Grenze) und jetzt − 1 s | 401 `expired` in beiden Fällen; jetzt + 1 s: 200 | P11 | T06 |
| AK-T14 | Dienstkonto deaktiviert, Mandant gesperrt | 401 `principal_inactive` | P11 | T06 |
| AK-T15 | Schlüssel-ID von Mandant B mit Zufallsteil und passender Prüfsumme von A | 401; kein Zugriff auf B | H2, MK-01 | T05 |
| AK-T16 | abschliessendes Leerzeichen, Zeilenumbruch, zwei Leerzeichen nach `Bearer`, Schema `Basic`, zwei `Authorization`-Header, Header über 256 Byte, Nicht-ASCII-Zeichen | 401 `header_invalid` bzw. `format_invalid` | P01–P03 | T06 |
| AK-T17 | Schema `bearer` klein | 200 | P02 | T06 |
| AK-T18 | Bearer-Header und Sitzungs-Cookie zugleich | 401 `ambiguous_credentials` | P01, MK-06 | T06 |
| AK-T19 | Erstellung: Klartext einmalig; erneutes Lesen der Ressource liefert nur Anzeigeform | Antwort ohne Digest/Pepper; Liste zeigt `gwk_<env>_<schlüssel-id>…` | G6 | T06 |
| AK-T20 | Kanarienschlüssel in allen Fällen AK-T01 bis AK-T18; Logs, Traces, Audit, Fehlerantworten durchsuchen | kein Treffer für Token, Zufallsteil, Digest (hex/base64) oder Pepper | G1–G4 | T08 |
| AK-T21 | Bodys und Header aller 401-Antworten aus AK-T03 bis AK-T18 | byteweise gleich bis auf `request_id` | 4.2 | T06 |
| AK-T22 | Zeitmessung: je 1000 Anfragen AK-T05 gegen AK-T11 | Mediane unterscheiden sich um weniger als die Index-Lookup-Streuung; Schwelle im Testplan festlegen | P08 | T06 |
| AK-T23 | Pepper-Eintrag fehlt beim Start oder hat 31 Byte | `/health/ready` nicht bereit; jede Anfrage 503 `SERVICE_UNAVAILABLE` (API-ABW-01), kein Lookup, kein Provideraufruf | PE3 | T03 |
| AK-T24 | Testvektor PS-01 | Prüfsumme `37Ls92`; alle 3724 Einzelzeichenersetzungen abgelehnt | 2.4 | – |
| AK-T25 | Kollision der Schlüssel-ID bei Erstellung (erzwungen) | neuer Wurf; nach drei Kollisionen 503 | 2.3 Regel 2 | – |

## 7. Änderungsvorschläge

| ID | Gegenstand | Vorschlag | Begründung |
|---|---|---|---|
| ÄV-AK-01 | Datenmodell 5/6.4: `gw_data_plane` darf `digest` nicht schreiben | neue Funktion `authn.rehash_api_key` (SECURITY DEFINER, Vergleich-und-Tausch, nur `digest` und `pepper_version`), ausführbar für `gw_auth_lookup`. Dazu braucht `gw_authn_definer` das Spaltenrecht `UPDATE (digest, pepper_version)` auf `app.api_keys` und eine `FOR UPDATE`-Policy; heute hat die Rolle dort nur `SELECT` | ermöglicht RO3 ohne breitere Tabellenrechte |
| ÄV-AK-02 | API-ABW-21: Zufallsteil Base64url | Base62, 43 Zeichen, plus Umgebungskennung und 6-stellige Prüfsumme; Gesamtlänge 67 | `-` unterbricht die Doppelklick-Auswahl; `_` im Zufallsteil macht die Zerlegung an `_` mehrdeutig (als Trenner ist `_` dagegen günstig, weil kein Base64-Zeichen und doppelklickfest [Q1]); Prüfsumme nach gängiger Praxis [Q1][Q2]; Base62 mit 43 Zeichen erreicht 256.03 Bit |
| ÄV-AK-03 | Master v0.2 §05 `api_keys` | Spalten `pepper_version`, `revoked_by`, `last_used_on` und `expires_at NOT NULL` in §05 aufnehmen | bereits im Datenmodell (GAP-DATA-17); Rotation des Peppers braucht das Versionsfeld |
| ÄV-AK-04 | Erlaubnisliste der Log-Felder (`log-regeln-und-schwaerzungsfilter.md`, F01 bis F34) | Felder `api_key_id` (UUID) und `api_key_prefix` (`^[a-z2-7]{8}$`) aufnehmen, nur ab P07 befüllt | G2 nennt sie als einzige zulässige Schlüsselbezüge; ohne Feld in der Liste würde der Logger sie verwerfen (`unknown_field`) |

GAP-DATA-17, Teil Scopes: Dieses Dokument übernimmt die Empfehlung des Datenmodells (Scopes am Dienstkonto). Das Schlüsselformat enthält keine Scopes und muss sich bei einer anderen Entscheidung nicht ändern.

## 8. Quellen (Abruf 15.12.2026)

- [Q1] GitHub Blog, «Behind GitHub's new authentication token formats»: https://github.blog/engineering/platform-security/behind-githubs-new-authentication-token-formats/ (umgeleitet auf blog.github.com)
- [Q2] GitHub Docs, «Secret scanning partner program»: https://docs.github.com/en/code-security/tutorials/secret-scanning-partner-program
- [Q3] Python-Dokumentation, Modul `hmac`: https://docs.python.org/3/library/hmac.html
- [Q4] RFC 2104, HMAC, Abschnitt 3: https://www.rfc-editor.org/rfc/rfc2104.html
- [Q5] AWS KMS Developer Guide, «HMAC keys in AWS KMS»: https://docs.aws.amazon.com/kms/latest/developerguide/hmac.html
- [Q6] RFC 6750, Bearer Token Usage, Abschnitte 3 und 3.1: https://www.rfc-editor.org/rfc/rfc6750.html
- UNVERIFIZIERT (Modellwissen): CRC32 erkennt alle Bündelfehler bis 32 Bit Länge; für Einzelzeichenänderungen im Testvektor PS-01 oben tatsächlich nachgerechnet.

## 9. Auswirkungen auf das Backlog

- IAM-01 (T06): Regeln P01 bis P14, Fälle AK-T01 bis AK-T25 als Akzeptanztests; Demo D1 mit Umgebungskennung `demo` und Pepper nach PE6.
- DB-01: `authn.rehash_api_key` (ÄV-AK-01).
- OPS-01: Runbook «Pepper rotieren» nach RO2 bis RO7; Secret-Store-Einträge nach PE2.
- SEC-01: eigene Secret-Scanner-Regel für `gwk_` mit Prüfsummenprüfung; Kanarientest AK-T20.
- PRIV-01: `gwk_`-Regel im Secret-Scanner der Privacy Engine (Klasse SECRET, Standard BLOCK) und im Präfixkatalog für R07.
- Log-Regeln: Felder `api_key_id` und `api_key_prefix` in die Erlaubnisliste (ÄV-AK-04).

## Offene Punkte

| ID | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-AK-01 | Umgebungskennungen | A: `live`/`test`/`demo`. B: eigene Kennung je Staging, CI, Entwicklung | A; mehr Kennungen bringen keinen Sicherheitsgewinn |
| OP-AK-02 | HMAC in der Anwendung oder im KMS | A: Pepper im Speicher (MVP). B: KMS-HMAC je Anfrage | A im MVP, B für On-Prem mit HSM in ADR-007 bewerten |
| OP-AK-03 | Frist für erzwungene Pepper-Umstellung (RO5) | 7, 30 oder 90 Tage | 30 Tage, im Runbook festlegen |
| OP-AK-04 | Meldung des Präfixes `gwk_` an externe Secret-Scanner-Programme | jetzt, nach Pilot, nie | nach Pilot; Präfix bis dahin stabil halten |
| OP-AK-05 | Schwelle für den Zeitmessungstest AK-T22 | im Testplan des QA-Tracks | gemeinsam mit Begrenzung der Anmeldeversuche festlegen |
