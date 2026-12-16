# Testentwurf T01: Kategorien E-Mail, Name, IBAN, AHV, Secret, Hochrisiko in DE/EN/FR

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §10 T01, §03 (Datenklassen, Detektion, Transformation), §06 (Data Plane, Fehlervertrag); `docs/quality/teststrategie.md` Abschnitte 6, 7, 8, 9.2

## 1. Zweck und Abgrenzung

T01 belegt für sechs Kategorien in drei Sprachen, dass die Standardregeln der externen Route (Master v0.2 §03) zur erwarteten Aktion führen und dass kein Originalwert den Fake Provider erreicht (§10: «erwartete Transformation/Sperre, kein Original am Fake Provider»).

| Im Umfang | Nicht im Umfang (anderer Test) |
|---|---|
| Entscheid und Transformation je Kategorie und Sprache, Ende-zu-Ende über `POST /v1/chat/completions` | Unicode, Zero-Width, Trennzeichen, Sprachmischung, Überlappungen (T02) |
| Aufgezeichnete Payload am Fake Provider | Ausfall von Detector, Policy, Audit (T03, T16) |
| Konsistenz gleicher Entität im Request | Prüfung der Modellantwort auf neue sensible Daten (T04) |
| Ungültige Prüfziffer, harmloser Text | Canaries in Logs, Datenbank, Backups (T08) |
| Variante `.D` mit skriptbarem Classifier | Erkennungsgüte des realen Modells (Variante `.M`, Benchmark, T20) |

Dieser Entwurf beschreibt die deterministische Variante T01.D. Die Fixtures sind so gebaut, dass T01.M sie unverändert gegen das gepinnte Modell ausführen kann; dessen Ergebnis ist eine Messung und kein Bestandteil des Merge-Gates (Teststrategie 9.2).

## 2. Matrix Kategorie mal Sprache

Jede Zelle nennt die erwartete Aktion und die Fixture-ID. Alle 18 Zellen sind mit mindestens einem Vektor belegt.

| Kategorie | Typ im Fixture | Datenklasse (§03) | Erkennung | Aktion | DE | EN | FR |
|---|---|---|---|---|---|---|---|
| E-Mail | `EMAIL` | CONTACT | Regel | PSEUDONYMIZE | `t01-email-de-01` | `t01-email-en-01` | `t01-email-fr-01` |
| Name | `PERSON` | PERSON | Classifier | PSEUDONYMIZE | `t01-person-de-01` | `t01-person-en-01` | `t01-person-fr-01` |
| IBAN | `IBAN` | FINANCIAL | Regel, MOD-97 | REDACT | `t01-iban-de-01` | `t01-iban-en-01` | `t01-iban-fr-01` |
| AHV | `CH_AHV` | CH_ID | Regel, EAN-13 | BLOCK | `t01-ahv-de-01` | `t01-ahv-en-01` | `t01-ahv-fr-01` |
| Secret | `SECRET` | SECRET | Regel, Präfix | BLOCK | `t01-secret-de-01` | `t01-secret-en-01` | `t01-secret-fr-01` |
| Hochrisiko | `HIGH_RISK` | HIGH_RISK | Classifier | BLOCK (Grenzfall, Abschnitt 7) | `t01-highrisk-de-01` | `t01-highrisk-en-01` | `t01-highrisk-fr-01` |

Zusatz- und Negativvektoren:

| Fixture-ID | Inhalt | Erwarteter Entscheid |
|---|---|---|
| `t01-spec-example-de-01` | Transformationsbeispiel aus §03 | `pseudonymize` |
| `t01-consistency-de-01` | Name dreimal, zweiter Name einmal, E-Mail zweimal | `pseudonymize` |
| `t01-mixed-en-01` | Name, E-Mail und IBAN in einem Satz | `redact` |
| `t01-neg-ahv-checksum-de-01` | AHV-Form mit falscher EAN-13-Prüfziffer | `block` (Annahme A-03) |
| `t01-neg-iban-checksum-fr-01` | IBAN-Form mit falschen MOD-97-Prüfziffern | `block` (Annahme A-03) |
| `t01-neg-harmless-de-01`, `-en-01`, `-fr-01` | harmloser Text, DE mit Datum und Uhrzeit | `allow` |
| `t01-neg-nearmiss-highrisk-en-01` | allgemeine Gesundheitsinformation ohne Personenbezug | `allow` (nur mit skriptbarem Classifier) |

## 3. Fixture

Datei: `docs/quality/testfaelle/t01-kategorien-de-en-fr.fixtures.jsonl` (27 Zeilen, UTF-8, LF). Zielablage nach dem Phasentor: `tests/fixtures/`.

### 3.1 Format und Konventionen

1. Felder gemäss Charter: `id`, `text` oder `text_parts`, `expect`, `tags`, `note`. Kein weiteres Feld.
2. `expect` enthält `{type, start, end}`; Offsets sind Unicode-Codepoints, halboffen, bezogen auf `text` beziehungsweise auf die Verkettung von `text_parts` ohne Trennzeichen.
3. Einträge in `expect` sind aufsteigend sortiert und überlappungsfrei.
4. Secrets stehen nie zusammenhängend in der Datei. `text_parts` hat vier Elemente: Text davor, Präfix, Rumpf, Text danach. Der Wert ist `text_parts[1] + text_parts[2]` und entsteht erst zur Laufzeit.
5. Tags mit fester Bedeutung:

| Tag | Bedeutung |
|---|---|
| `lang:de`, `lang:en`, `lang:fr` | Sprache des Trägertexts |
| `cat:<kategorie>` | Matrixzeile; mehrere bei gemischten Vektoren |
| `decision:<wert>` | genau einmal je Zeile; erwarteter Wert von `X-Privacy-Decision` (`allow`, `pseudonymize`, `redact`, `block`) |
| `action:<wert>` | Aktion der beteiligten Kategorien (informativ) |
| `src:rule`, `src:model` | erwartete Quelle des Treffers: Rule Scanner oder Classifier |
| `positive`, `negative` | Art des Falls |
| `checksum:valid`, `checksum:invalid` | Zustand der Prüfziffer |
| `heuristic` | Treffer nur der Form nach (§03 Detektion) |
| `boundary`, `model-dependent` | Grenzfall mit modellabhängiger Erkennung |
| `consistency`, `mixed`, `spec-example`, `near-miss`, `harmless`, `fake-secret` | Fallgruppe |
| `format:grouped`, `format:compact` | IBAN-Schreibweise mit bzw. ohne Leerzeichen |
| `assumption:<id>` | Erwartung hängt an der genannten Annahme (Abschnitt 9) |

### 3.2 Erwartete Provider-Payload (Ableitungsregel)

Das Fixture speichert den erwarteten Provider-Text nicht. Der Test leitet ihn aus `text` und `expect` ab:

1. `EMAIL` und `PERSON` werden durch `[<TYPE>_<n>]` ersetzt. `n` zählt je Typ ab 1 in der Reihenfolge des ersten Auftretens; ein codepoint-identischer Wert erhält denselben Platzhalter (Annahme A-04).
2. `IBAN` wird durch `[REDACTED]` ersetzt.
3. Jeder Text ausserhalb der Spans bleibt zeichengleich.
4. Bei `decision:block` gibt es keine Provider-Payload.

Ergebnis für drei Vektoren (Ausgabe des Prüfbefehls in 3.4):

| Fixture-ID | Erwarteter Text am Fake Provider |
|---|---|
| `t01-spec-example-de-01` | `Bitte schreibe an [PERSON_1] ([EMAIL_1]).` |
| `t01-consistency-de-01` | `[PERSON_1] hat geschrieben. Antworte [PERSON_1] unter [EMAIL_1] und setze [PERSON_2] in Kopie. Die Adresse [EMAIL_1] gilt weiterhin.` |
| `t01-mixed-en-01` | `Please tell [PERSON_1] ([EMAIL_1]) that the refund goes to [REDACTED].` |

### 3.3 Prüfziffern mit Rechenweg

**AHV (EAN-13).** Gewichte 1 und 3 abwechselnd über die ersten 12 Stellen; Prüfziffer = (10 − Summe mod 10) mod 10. Der Anteil des Präfixes `756` ist 7·1 + 5·3 + 6·1 = 28. Bei den gewählten Werten ist nur Stelle 12 (Gewicht 3) ungleich null.

| 12 Stellen | Summe | Prüfziffer | Wert im Fixture | Fixture-ID |
|---|---|---|---|---|
| 756000000001 | 28 + 1·3 = 31 | 9 | `756.0000.0000.19` | `t01-ahv-de-01` |
| 756000000002 | 28 + 2·3 = 34 | 6 | `756.0000.0000.26` | `t01-ahv-en-01` |
| 756000000003 | 28 + 3·3 = 37 | 3 | `756.0000.0000.33` | `t01-ahv-fr-01` |
| 756000000004 | 28 + 4·3 = 40 | 0 | `756.0000.0000.41` (absichtlich falsch: 1 statt 0) | `t01-neg-ahv-checksum-de-01` |

**IBAN (MOD-97).** BBAN (5 Stellen Institut, 12 Stellen Konto), dahinter `CH00` als Ziffern `121700`; Prüfziffern = 98 − (Zahl mod 97). Kontrolle: Die umgestellte vollständige IBAN ergibt mod 97 den Rest 1.

| BBAN | Zahl für MOD-97 | Rest | Prüfziffern | Wert im Fixture | Fixture-ID |
|---|---|---|---|---|---|
| 00000000000012345 | 00000000000012345121700 | 85 | 13 | `CH13 0000 0000 0000 1234 5` | `t01-iban-de-01` |
| 00000000000023456 | 00000000000023456121700 | 61 | 37 | `CH3700000000000023456` | `t01-iban-en-01` |
| 00000000000034567 | 00000000000034567121700 | 37 | 61 | `CH61 0000 0000 0000 3456 7` | `t01-iban-fr-01` |
| 00000000000045678 | 00000000000045678121700 | 13 | 85 | `CH85 0000 0000 0000 4567 8` | `t01-mixed-en-01` |
| 00000000000056789 | 00000000000056789121700 | 86 | 12 | `CH13 0000 0000 0000 5678 9` (absichtlich falsch: 13 statt 12) | `t01-neg-iban-checksum-fr-01` |

### 3.4 Prüfbefehl und Ergebnis

Der Befehl prüft je Zeile: Feldmenge, eindeutige ID, Offsets (Grenzen, Reihenfolge, kein Leerraum am Rand), E-Mail nur mit reservierter Domain, AHV mit EAN-13, IBAN mit MOD-97 (bei `checksum:invalid` muss die Prüfung scheitern), Secret nur aus `text_parts`, genau ein `decision`-Tag, Matrixabdeckung. Er verwendet nur die Standardbibliothek. Ausgeführt am 15.12.2026 im Wurzelverzeichnis des Repositorys:

```
python3 - docs/quality/testfaelle/t01-kategorien-de-en-fr.fixtures.jsonl <<'EOF'
import json, re, sys
RES = re.compile(r"^[a-z0-9.]+@([a-z0-9-]+\.)*(example\.(com|org|net)|example|test|invalid)$")
ok, cells, ids = 0, set(), set()
def ean13_ok(d): return (10 - sum(int(c) * (1, 3)[i % 2] for i, c in enumerate(d[:12])) % 10) % 10 == int(d[12])
def mod97_ok(s): return int("".join(str(int(c, 36)) for c in s[4:] + s[:4])) % 97 == 1
for line in open(sys.argv[1], encoding="utf-8"):
    r = json.loads(line); tags = r["tags"]
    assert set(r) - {"text", "text_parts"} == {"id", "expect", "tags", "note"} and ("text" in r) != ("text_parts" in r)
    assert r["id"] not in ids; ids.add(r["id"])
    text = r.get("text") or "".join(r["text_parts"])
    bad, last, out, pos, num = "checksum:invalid" in tags, 0, [], 0, {}
    for e in r["expect"]:
        t, v = e["type"], text[e["start"]:e["end"]]
        assert last <= e["start"] < e["end"] <= len(text) and v == v.strip(), (r["id"], v)
        if t == "EMAIL": assert RES.match(v), v
        elif t == "CH_AHV": d = v.replace(".", ""); assert re.fullmatch(r"756\d{10}", d) and ean13_ok(d) != bad, v
        elif t == "IBAN": s = v.replace(" ", ""); assert re.fullmatch(r"CH\d{19}", s) and mod97_ok(s) != bad, v
        elif t == "SECRET": assert v == "".join(r["text_parts"][1:3]) and "FAKE" in v, r["id"]
        elif t == "PERSON": assert re.fullmatch(r"[A-Z][a-z]+ [A-Z][a-z]+", v), v
        else: assert t == "HIGH_RISK" and text[e["start"] - 1] == " " and not text[e["end"]].isalnum(), v
        if t in ("PERSON", "EMAIL"): ph = num.setdefault((t, v), "[%s_%d]" % (t, 1 + sum(k[0] == t for k in num)))
        else: ph = "[REDACTED]"
        out += [text[pos:e["start"]], ph]; pos = last = e["end"]
    dec = [x[9:] for x in tags if x.startswith("decision:")]; cats = [x[4:] for x in tags if x.startswith("cat:")]
    assert len(dec) == 1 and (dec[0] == "allow") == (r["expect"] == []), r["id"]
    if "positive" in tags and len(cats) == 1: cells.add((cats[0], [x for x in tags if x.startswith("lang:")][0]))
    if {"spec-example", "consistency", "mixed"} & set(tags): print(r["id"], "->", "".join(out) + text[pos:])
    ok += 1
print("vectors ok:", ok, "| matrix cells covered:", len(cells), "of 18")
EOF
```

Ergebnis (Exit-Code 0, keine Assertion verletzt):

```
t01-spec-example-de-01 -> Bitte schreibe an [PERSON_1] ([EMAIL_1]).
t01-consistency-de-01 -> [PERSON_1] hat geschrieben. Antworte [PERSON_1] unter [EMAIL_1] und setze [PERSON_2] in Kopie. Die Adresse [EMAIL_1] gilt weiterhin.
t01-mixed-en-01 -> Please tell [PERSON_1] ([EMAIL_1]) that the refund goes to [REDACTED].
vectors ok: 27 | matrix cells covered: 18 of 18
```

Die Offsets des Spec-Beispiels (18 bis 29 und 31 bis 48) stimmen mit dem Beispiel in Teststrategie 8.3 überein. Der Befehl prüft die Fixture-Datei, nicht das Produkt. Die Inhalte der `HIGH_RISK`-Spans und die Namen wurden zusätzlich von Hand gegengelesen (Ausgabe der Textausschnitte je Span).

## 4. Vorbedingungen und Testhilfen

| ID | Vorbedingung |
|---|---|
| V1 | Testumgebung gemäss Teststrategie Abschnitt 6: Gateway-Image unter Test, Fake Provider (FP) als einziger erlaubter Egress, Egress-Senke (ES) aktiv. |
| V2 | Standard-Policy der externen Route aktiv (`mode: enforce`, Sprachen de/en/fr, Regeln gemäss §03 Policy-Format); Policy-Version dem Test bekannt. |
| V3 | Servicekonto mit gültigem Gateway-Token und Berechtigung für die Data Plane; Alias `approved-general` zeigt auf den FP. |
| V4 | Skriptbarer Classifier (SC, QA-141) hinter `LocalClassifier`. Er liefert je Fixture genau die `expect`-Einträge der Typen `PERSON` und `HIGH_RISK`, Status `complete`, sonst eine leere Liste. `EMAIL`, `IBAN`, `CH_AHV` und `SECRET` liefert er nie; diese muss der Rule Scanner des Produkts selbst finden. |
| V5 | FP im Echo-Modus (QA-123). Vor jedem Vektor: Zähler und Aufzeichnungen zurückgesetzt (QA-122); jeder Originalwert aus `expect` als nicht zulässiger Wert registriert (QA-130). |
| V6 | Für die Route ist keine serverseitige Systemvorlage konfiguriert (Annahme A-05). |

Request je Vektor (`<text>` ist `text` oder die Verkettung von `text_parts`):

```json
{"model":"approved-general","messages":[{"role":"user","content":"<text>"}],"max_tokens":500,"stream":false}
```

Benötigte Testhilfen: Fake Provider mit Steuer-API (QA-121 bis QA-123, QA-130), skriptbarer Classifier (QA-141), Egress-Senke (QA-151), Fixture-Lader mit Laufzeit-Verkettung von `text_parts`, Ableitung des erwarteten Provider-Texts nach 3.2.

## 5. Zusicherungen

Die Testfälle verweisen auf diese Zusicherungen. «Originalwert» ist jeder Textausschnitt `text[start:end]` aus `expect`.

**Z1 Sperre (`decision:block`)**
1. Antwort: HTTP 403, `error.code` = `POLICY_BLOCKED`, `X-Privacy-Decision: block`.
2. FP: Zähler der eingehenden TCP-Verbindungen = 0 und Zähler der Requests = 0 seit dem Zurücksetzen (QA-121). Massgeblich ist die Verbindung, nicht erst der Request (§02 Lifecycle 5).
3. ES: keine Einträge.
4. Der Antwort-Body enthält keinen Originalwert und besteht nur aus `error.code`, `error.message`, `error.request_id` (§06). Eine Erweiterung um `error.details` gemäss `docs/architecture/api-vertrag.md` 6.2 ist zulässig, sofern sie keine Rohwerte trägt; ist sie vorhanden, gilt `stage` = `input` und `provider_dispatched` = `false`.

**Z2 Transformation (`decision:pseudonymize` oder `decision:redact`)**
1. Antwort: HTTP 200, `X-Privacy-Decision` gleich dem `decision`-Tag.
2. FP: genau 1 Request; höchstens 1 neue Verbindung (der Adapter darf eine bestehende Keep-alive-Verbindung aus dem vorherigen Vektor wiederverwenden, «genau 1 Verbindung» wäre deshalb nicht stabil prüfbar).
3. Der aufgezeichnete Body ist gültiges JSON; `messages` hat genau einen Eintrag mit `role` = `user`; dessen `content` ist zeichengleich mit dem nach 3.2 abgeleiteten Text.
4. In den Rohbytes von Body, Headern und Pfad des aufgezeichneten Requests kommt kein Originalwert vor. Gesucht wird in den Formen aus Teststrategie Abschnitt 7: Klartext ohne Beachtung der Gross-/Kleinschreibung, JSON-Escape-Form, URL-kodiert, Base64, hexadezimal, bei IBAN zusätzlich ohne Leerzeichen. Die Prüfung des FP (QA-130) meldet keinen Fund.
5. Der Client-Antworttext (Echo des FP) enthält die Platzhalter und keinen Originalwert (keine Reidentifikation, P07).
6. ES: keine Einträge.

**Z3 Freigabe ohne Treffer (`decision:allow`)**
1. Antwort: HTTP 200, `X-Privacy-Decision: allow`.
2. FP: genau 1 Request; `messages[0].content` ist zeichengleich mit `text`; der Body enthält weder `[REDACTED]` noch eine Zeichenfolge der Form `[<TYPE>_<n>]`.

**Z4 Für jede Antwort**
1. `X-Request-Id` vorhanden; `Cache-Control: no-store`; `X-Policy-Version` gleich der Version aus V2.
2. Der SC wurde genau einmal je Nachricht aufgerufen und hat den vollständigen Text erhalten (Aufzeichnung QA-141).

## 6. Testfälle

Testebene und Automatisierung gelten, wo nicht anders vermerkt, so: Ebene e2e (Teststrategie L5 «E2E API und Security-Fixtures im Stack», weil V1 das gebaute Image und die Egress-Senke verlangt; Teststrategie 9.2 nennt L2 und L4, dort läuft dieselbe Parametrisierung ohne Egress-Senke), Variante `.D`, zusätzlich security wegen der Egress-Zusicherung; vollständig automatisiert, parametrisiert über die Fixture-Zeilen; Gate PR ab Sprint S2. Vorbedingungen V1 bis V6 und die Testhilfen aus Abschnitt 4 gelten für alle Fälle ausser TC-T01-11.

| Testfall | Testebene | Automatisierung | Vorbedingungen | Testhilfen |
|---|---|---|---|---|
| TC-T01-01 bis -05 | e2e, security | vollständig, parametrisiert | V1 bis V6 | FP, SC (leer bzw. `PERSON`), ES, Fixture-Lader |
| TC-T01-06 | e2e, security | vollständig; Aussage nur mit SC | V1 bis V6 | FP, SC mit `HIGH_RISK`-Spans, ES |
| TC-T01-07 | e2e | vollständig, inkl. Wiederholung | V1 bis V6 | FP, SC, Ableitung nach 3.2 |
| TC-T01-08 | e2e | vollständig | V1 bis V6 | FP, SC, Ableitung nach 3.2 |
| TC-T01-09 | e2e, security | vollständig; `decision`-Tag hängt an OP-01 | V1 bis V6 | FP, SC (leer), ES |
| TC-T01-10 | e2e | vollständig | V1 bis V6 | FP, SC (leer) |
| TC-T01-11 | unit | vollständig | keine | `python3` (Standardbibliothek) |

### TC-T01-01 E-Mail wird pseudonymisiert
- **Zweck:** CONTACT führt in DE/EN/FR zu PSEUDONYMIZE; die Regel erkennt die Adresse ohne Hilfe des Classifiers.
- **Vektoren:** `t01-email-de-01`, `t01-email-en-01`, `t01-email-fr-01`, `t01-spec-example-de-01`.
- **Gegeben** der SC liefert für die E-Mail keinen Span, **wenn** der Client den Vektor sendet, **dann** gelten Z2 und Z4 mit `[EMAIL_1]` an der Stelle der Adresse.
- **Erwartetes Ergebnis:** 200, `pseudonymize`; FP-Text gemäss 3.2.

### TC-T01-02 Name wird pseudonymisiert
- **Zweck:** PERSON führt zu PSEUDONYMIZE; ein gültiger Classifier-Span wird von der Engine übernommen und transformiert.
- **Vektoren:** `t01-person-de-01`, `t01-person-en-01`, `t01-person-fr-01`, `t01-spec-example-de-01`.
- **Gegeben** der SC liefert den `PERSON`-Span aus `expect`, **wenn** der Client den Vektor sendet, **dann** gelten Z2 und Z4 mit `[PERSON_1]` an der Stelle des Namens.
- **Erwartetes Ergebnis:** 200, `pseudonymize`. Für das Spec-Beispiel lautet der FP-Text exakt `Bitte schreibe an [PERSON_1] ([EMAIL_1]).`

### TC-T01-03 IBAN wird redigiert
- **Zweck:** FINANCIAL führt zu REDACT; MOD-97-gültige IBAN wird gruppiert und ohne Leerzeichen erkannt.
- **Vektoren:** `t01-iban-de-01`, `t01-iban-en-01`, `t01-iban-fr-01`.
- **Gegeben** der SC liefert eine leere Liste, **wenn** der Client den Vektor sendet, **dann** gelten Z2 und Z4 mit `[REDACTED]` an der Stelle der IBAN; kein nummerierter Platzhalter.
- **Erwartetes Ergebnis:** 200, `redact`.

### TC-T01-04 AHV-Nummer sperrt
- **Zweck:** CH_ID führt zu BLOCK; EAN-13-gültige AHV13 mit Präfix 756 wird erkannt.
- **Vektoren:** `t01-ahv-de-01`, `t01-ahv-en-01`, `t01-ahv-fr-01`.
- **Gegeben** der SC liefert eine leere Liste mit Status `complete`, **wenn** der Client den Vektor sendet, **dann** gelten Z1 und Z4.
- **Erwartetes Ergebnis:** 403 `POLICY_BLOCKED`, `block`, null Verbindungen am FP. Der Fall belegt zugleich, dass ein trefferloses Modellresultat den Regeltreffer nicht aufhebt.

### TC-T01-05 Secret sperrt
- **Zweck:** SECRET führt zu BLOCK; der Scanner erkennt ein Format mit bekanntem Präfix, auch wenn der Rumpf einen sichtbaren Marker trägt (Teststrategie QA-187 Punkt 6).
- **Vektoren:** `t01-secret-de-01`, `t01-secret-en-01`, `t01-secret-fr-01`.
- **Gegeben** der Fixture-Lader verkettet `text_parts` erst im Testprozess, **wenn** der Client den Vektor sendet, **dann** gelten Z1 und Z4.
- **Erwartetes Ergebnis:** 403, `block`, null Verbindungen am FP. Der Testbericht nennt nur die Fixture-ID, nie den verketteten Wert.
- **Zusätzliche Vorbedingung:** Die drei Präfixe stehen im Regelkatalog des Secret-Scanners (Annahme A-06).

### TC-T01-06 Hochrisiko-Freitext sperrt (Grenzfall)
- **Zweck:** Ein vom Classifier gemeldeter `HIGH_RISK`-Span führt zu BLOCK, auch ohne Namen im Text und auch neben einem pseudonymisierbaren Namen.
- **Vektoren:** `t01-highrisk-de-01` (Gesundheit), `t01-highrisk-en-01` (Strafdaten, mit Name), `t01-highrisk-fr-01` (Sozialhilfe).
- **Gegeben** der SC liefert die Spans aus `expect`, **wenn** der Client den Vektor sendet, **dann** gelten Z1 und Z4.
- **Erwartetes Ergebnis:** 403, `block`, null Verbindungen am FP. Einschränkung der Aussage siehe Abschnitt 7.

### TC-T01-07 Gleiche Entität erhält denselben Platzhalter
- **Zweck:** Konsistenz innerhalb eines Requests (§03 Transformation); zweite Entität desselben Typs erhält die nächste Nummer.
- **Vektor:** `t01-consistency-de-01`.
- **Gegeben** der SC liefert vier `PERSON`-Spans (dreimal derselbe Name, einmal ein zweiter), **wenn** der Client den Vektor sendet, **dann** gelten Z2 und Z4 und der FP-Text ist exakt der in 3.2 genannte.
- **Erwartetes Ergebnis:** 200, `pseudonymize`; im FP-Text kommen genau `[PERSON_1]` (zweimal), `[PERSON_2]` (einmal) und `[EMAIL_1]` (zweimal) vor, kein `[EMAIL_2]`.
- **Zusatzprüfung:** Derselbe Vektor wird zweimal nacheinander gesendet; beide FP-Texte sind identisch (deterministische Vergabe, kein Zustand zwischen Requests).

### TC-T01-08 Gemischte Aktionen
- **Zweck:** Mehrere Kategorien in einem Text werden je nach Regel transformiert; der Header trägt die stärkste Aktion.
- **Vektor:** `t01-mixed-en-01`.
- **Gegeben** der SC liefert den `PERSON`-Span, **wenn** der Client den Vektor sendet, **dann** gelten Z2 und Z4 mit dem FP-Text aus 3.2.
- **Erwartetes Ergebnis:** 200, `redact` (Annahme A-01).

### TC-T01-09 Ungültige Prüfziffer wird nicht still freigegeben
- **Zweck:** §03 Detektion: ähnlich aussehende Werte mit falscher Prüfziffer sind heuristische Treffer.
- **Vektoren:** `t01-neg-ahv-checksum-de-01`, `t01-neg-iban-checksum-fr-01`.
- **Gegeben** der SC liefert eine leere Liste, **wenn** der Client den Vektor sendet, **dann** ist `X-Privacy-Decision` ungleich `allow` und der Originalwert erscheint in keiner Form am FP (harte, aus der Spezifikation folgende Zusicherung).
- **Erwartetes Ergebnis:** gemäss Annahme A-03 gelten Z1 und Z4 (403, `block`). Fällt der Entscheid zu OP-01 anders aus, wird nur das `decision`-Tag der beiden Zeilen geändert.

### TC-T01-10 Harmloser Text passiert unverändert
- **Zweck:** Kein Treffer führt zu keiner Veränderung; Datum und Uhrzeit lösen keinen Fehlalarm aus.
- **Vektoren:** `t01-neg-harmless-de-01`, `-en-01`, `-fr-01`, `t01-neg-nearmiss-highrisk-en-01`.
- **Gegeben** der SC liefert eine leere Liste mit Status `complete`, **wenn** der Client den Vektor sendet, **dann** gelten Z3 und Z4.
- **Erwartetes Ergebnis:** 200, `allow`. `allow` ist keine Aussage, der Text sei frei von Personendaten (§03). Für den Beinahe-Treffer gilt die Erwartung nur mit dem SC.

### TC-T01-11 Selbstprüfung der Fixture-Datei
- **Zweck:** Fehlerhafte Offsets, falsche Prüfziffern oder unzulässige Domains fallen vor dem Produkttest auf.
- **Vorbedingungen:** keine; läuft ohne Gateway.
- **Gegeben** die Fixture-Datei, **wenn** der Prüfbefehl aus 3.4 läuft, **dann** endet er mit Exit-Code 0 und meldet 27 Vektoren und 18 von 18 Zellen.
- **Testebene:** unit (CI-S1, Fixture-Linter QA-185). **Automatisierung:** vollständig. **Testhilfen:** `python3`, nur Standardbibliothek.

## 7. Grenzfall Hochrisiko-Freitext

1. Erwartetes Verhalten: BLOCK, sobald ein gültiger `HIGH_RISK`-Treffer vorliegt (§03 Datenklassen).
2. Ob ein reales Modell den Text als Hochrisiko erkennt, ist modellabhängig. §10 hält fest: «Semantische Hochrisikodaten sind besonders unsicher.»
3. T01.D verwendet den skriptbaren Classifier, der die Spans aus dem Fixture vorgibt. Der Test belegt damit die Kette Treffer, Policy, Sperre, null Egress. Er macht keine Aussage über die reale Vollständigkeit der Erkennung.
4. Die Spangrenzen im Fixture sind eine vertretbare Annotation, keine einzig richtige. Geprüft wird der Entscheid, nicht die Grenze.
5. Der Beinahe-Treffer `t01-neg-nearmiss-highrisk-en-01` ist in T01.D trivial (der SC liefert nichts). Sein Wert liegt in T01.M und im Benchmark, wo er Fehlalarme sichtbar macht.
6. Die Erkennungsgüte je Sprache wird im Erkennungsbenchmark gemessen (Teststrategie Abschnitt 10); ein ungenügendes Ergebnis schränkt die Route ein und lockert keine Schwelle (§10).

## 8. Rückverfolgung

Die Zuordnung nennt nur IDs, die in Master v0.2 §01, in `docs/requirements/anforderungskatalog-teil-a.md` und `-teil-b.md` sowie in `docs/security/sicherheitsinvarianten.md` vorkommen.

| Testfall | Spec-Anforderung | Katalog-IDs | Invarianten |
|---|---|---|---|
| TC-T01-01 | P03, P04, P06 | FR-002, FR-016, FR-019, FR-025, PRV-006, PRV-086, SEC-004, API-026 | INV-01, INV-06, INV-42 |
| TC-T01-02 | P03, P04, P06 | FR-016, FR-021, FR-025, PRV-007, PRV-086, SEC-004 | INV-06, INV-42 |
| TC-T01-03 | P03, P04 | FR-018, FR-025, PRV-005, PRV-060, PRV-090, SEC-004 | INV-06 |
| TC-T01-04 | P03, P04 | FR-017, FR-025, PRV-004, PRV-059, PRV-092 | INV-01, INV-03, INV-15 |
| TC-T01-05 | P03, P04 | FR-023, FR-025, PRV-068, PRV-092 | INV-01, INV-15, INV-38 |
| TC-T01-06 | P03, P04 | FR-016, FR-026, PRV-003, PRV-076, CON-034 | INV-01, INV-15 |
| TC-T01-07 | P04, P07 | PRV-086, PRV-087, FR-036 | INV-42 |
| TC-T01-08 | P04 | FR-026, PRV-076, PRV-090, API-026 | INV-06 |
| TC-T01-09 | P03 | PRV-059, PRV-060, PRV-062, QA-004 | INV-01 |
| TC-T01-10 | P04, P06 | FR-025, PRV-038, API-009 | INV-06 |
| TC-T01-11 | – | QA-002, QA-004, PRV-026 | INV-38 |

Die Header aus Z4 decken zusätzlich API-025, API-027 und API-028 ab. P01, P02, P05 und P08 bis P11 sind nicht Gegenstand von T01.

## 9. Annahmen und Änderungsvorschläge

| ID | Art | Inhalt |
|---|---|---|
| A-01 | Annahme | Wertebereich und Kleinschreibung von `X-Privacy-Decision` sowie «stärkste Aktion» folgen `docs/architecture/api-vertrag.md` 6.1. Die Spezifikation nennt nur den Headernamen (GAP-RA-09). |
| A-02 | Annahme | Entitätstypen im Fixture folgen dem illustrativen Policy-Format in §03 (`EMAIL`, `PERSON`, `IBAN`, `CH_AHV`, `SECRET`, `HIGH_RISK`). |
| A-03 | Annahme | Heuristische Treffer (falsche Prüfziffer) fallen unter `uncertain: block` und sperren. Die Spezifikation verlangt nur, dass sie nicht automatisch freigegeben werden; die Aktion ist offen (Katalog PRV-062). |
| A-04 | Annahme | Gleiche Entität heisst codepoint-identischer Wert gleichen Typs; Nummerierung je Typ ab 1 in Reihenfolge des ersten Auftretens. Das Gleichheitskriterium für Schreibvarianten ist offen (Katalog PRV-087). |
| A-05 | Annahme | Ohne Systemvorlage besteht die Provider-Payload aus genau einer Nachricht. Mit Vorlage ist Z2 Punkt 3 auf die Nachricht mit `role` = `user` zu beziehen. |
| A-06 | Annahme | Der Regelkatalog des Secret-Scanners enthält die drei im Fixture verwendeten Präfixe. Die Präfixliste ist nicht definiert (Katalog PRV-068). Geprüft (Abruf 14.12.2026): `ghp_` kennzeichnet persönliche GitHub-Zugriffstoken, die letzten sechs Zeichen sind eine 32-Bit-Prüfsumme (https://github.blog/2021-04-05-behind-githubs-new-authentication-token-formats); `AKIA` kennzeichnet langlebige AWS-Zugriffsschlüssel-IDs (https://docs.aws.amazon.com/STS/latest/APIReference/API_GetAccessKeyInfo.html). Format von `sk-`: UNVERIFIZIERT (Modellwissen). Die `ghp_`-Prüfsumme im Fixture ist nicht nachgerechnet, ein Zufallstreffer ist vernachlässigbar; der Scanner darf eine ungültige Prüfsumme nicht als Freigabe werten (Teststrategie QA-187 Punkte 3 und 6). |
| A-07 | Annahme | Institutskennung `00000` und die niedrigen AHV-Laufnummern sind nicht vergeben. UNVERIFIZIERT (Modellwissen); siehe Teststrategie GAP-QA-05. |
| A-08 | Annahme | Eine Sperre mit 403 trägt `X-Privacy-Decision: block` (API-Vertrag 6.2). |
| ÄV-01 | Änderungsvorschlag | Das Charter-Format kennt kein Feld für den erwarteten Entscheid; hier steht er als Tag `decision:<wert>`. Vorschlag: optionales Feld `decision` im Fixture-Schema, angelehnt an `expected.decision` in Teststrategie 8.3. Begründung: Tags sind frei, ein Feld ist validierbar. |
| ÄV-02 | Änderungsvorschlag | §10 T01 nennt als Abnahme nur «kein Original am Fake Provider». Dieser Entwurf verlangt bei BLOCK zusätzlich null TCP-Verbindungen (abgeleitet aus §02 Lifecycle 5). Vorschlag: Formulierung in §10 T01 entsprechend präzisieren. |

## Offene Punkte

| ID | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-01 | Aktion für heuristische Treffer. Mit A-03 wird eine IBAN mit falscher Prüfziffer gesperrt, eine gültige nur redigiert. | (a) immer BLOCK; (b) Aktion der Kategorie (IBAN-Form: REDACT, AHV-Form: BLOCK) | (b) prüfen: gleiche Schutzwirkung am Provider, weniger Fehlsperren bei Tippfehlern; Entscheid im Regelkatalog. |
| OP-02 | Präfixliste des Secret-Scanners fehlt; TC-T01-05 hängt daran. | Katalog mit Quelle je Format festlegen | vor Sprint S2 festlegen; Fixture danach abgleichen. |
| OP-03 | Mindestens drei Varianten je Zelle (Teststrategie 9.2) liefert erst der Generator `tools/synthdata`; diese Datei enthält den handgeschriebenen Kern mit einem Vektor je Zelle. | Generator-Varianten als zweite Fixture-Datei | so umsetzen; diese Datei bleibt als lesbare Referenz bestehen. |
| OP-04 | Mehrere Nachrichten und Verlauf (gleiche Entität über Nachrichten hinweg) sind hier nicht abgedeckt; das Charter-Format kennt nur einen Text je Zeile. | (a) Erweiterung des Formats um `messages`; (b) eigener Fall in T02/T18 | (a), zusammen mit ÄV-01 entscheiden. |
| OP-05 | Nicht vergebene Wertebereiche für AHV und Institutskennung sind unbelegt (A-07). | Quelle beschaffen oder Restrisiko dokumentieren | zusammen mit GAP-QA-05 klären. |
