# Testentwurf T02: Unicode, Zero-Width, Trennzeichen, Sprachmischung, Überlappungen

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §10 T02, §03 (Detektion, Lokaler KI-Classifier, Policy-Format, Transformation, Fail closed), §06 (Fehlervertrag); `docs/quality/teststrategie.md` Abschnitte 6, 7, 8, 9.2

## 1. Zweck und Abgrenzung

T02 belegt, dass die Privacy-Bibliothek Treffer exakt auf das Original abbildet oder sperrt (§10: «korrekte Spans oder Block; keine unsichere Weitergabe»). Schwerpunkt ist die Unit-Ebene von `packages/privacy`; ein End-to-End-Fall prüft die Payload am Fake Provider.

| Im Umfang | Nicht im Umfang (anderer Test) |
|---|---|
| NFKC-Analyseansicht mit Offset-Mapping, Mappingfehler | Kategorien je Sprache ohne Unicode-Besonderheiten (T01) |
| Zero-Width-Zeichen in AHV, IBAN, E-Mail | Erfundene oder widersprüchliche Modell-Spans im Detail (T17) |
| Trennzeichenvarianten, Zeichen ausserhalb der BMP | Überlänge, Chunking (T18) |
| Sprachmischung DE/EN/FR, unbekannte Sprache | Base64 und andere Kodierungen (PRV-070, eigener Katalog) |
| Auflösung überlappender Treffer | Erkennungsgüte des realen Modells (Benchmark, T20) |

## 2. Begriffe und Konventionen

1. **Original:** Text, wie er im Request steht. Alle Offsets in `expect` beziehen sich darauf, in Unicode-Codepoints, halboffen `[start, end)`.
2. **Analyseansicht:** NFKC je Segment (Basiszeichen plus folgende kombinierende Zeichen), Zero-Width-Zeichen entfernt (Annahme A2, A3). Rule Scanner und Classifier arbeiten auf dieser Ansicht; jede Grenze wird über das Mapping ins Original zurückgeführt.
3. **Mappingfehler:** Eine Spangrenze der Analyseansicht fällt nicht auf eine Segmentgrenze, liegt ausserhalb des Textes, oder der gemeldete Wert stimmt nicht mit dem Slice überein. Folge: Sperre, `reason` = `NOT_ANALYZABLE` (Annahme A6).
4. **`outcome`** ist das Ergebnis der Detektionsstufe: `spans` (validierte Spans an die Policy) oder `block` (Sperre vor der Policy). **`decision`** ist der erwartete Entscheid nach Standard-Policy §03 (`allow`, `pseudonymize`, `redact`, `block`). Bei `outcome` = `spans` und `decision` = `block` sind die Spans korrekt, der Request wird aber nach Policy-Regel gesperrt (zum Beispiel AHV).
5. Aktionsrang nach §03: BLOCK (CH_AHV) > REDACT (IBAN) > PSEUDONYMIZE (EMAIL, PHONE, PERSON) > ALLOW.

## 3. Fixture

Datei: `docs/quality/testfaelle/t02-unicode-spans-ueberlappungen.fixtures.jsonl` (40 Zeilen, UTF-8, LF). Unsichtbare und leicht verwechselbare Zeichen stehen in der Datei als JSON-Escape (`​`). Zielablage nach dem Phasentor: `tests/fixtures/`.

| Feld | Pflicht | Bedeutung |
|---|---|---|
| `id`, `text`, `expect`, `tags`, `note` | ja | Charter §10 Regel 7; `expect` sortiert, überlappungsfrei |
| `outcome`, `decision` | ja | siehe Abschnitt 2 Regel 4 (Änderungsvorschlag ÄV-03) |
| `reason` | bei `outcome` = `block` | `NOT_ANALYZABLE` oder `UNSUPPORTED_LANGUAGE` |
| `classifier` | optional | Antwort des skriptbaren Classifiers; Offsets in der Analyseansicht (Annahme A1) |
| `candidates` | optional | Eingabe direkt an den Resolver (`source`: `rule` oder `model`); `expect` ist dann dessen Ausgabe |
| `lang` | optional | Gold-Sprachen für das Double der Spracherkennung |
| `transformed` | optional | erwartete Versandfassung (nur `t02-e-01`) |

Keine Schlüssel- oder Tokenformate im Fixture; `text_parts` wird daher nicht benötigt.

### 3.1 Vektoren und Erwartung

«Span» nennt die erwarteten Original-Offsets, «Block» die Sperre der Detektionsstufe.

| ID | Inhalt (Kurzbeschreibung) | Erwartung | `decision` |
|---|---|---|---|
| t02-n-01 | AHV mit Vollbreite-Ziffern U+FF10..U+FF19 und Vollbreite-Punkt U+FF0E | Span CH_AHV 8..24 | block |
| t02-n-02 | IBAN mit Vollbreite-Buchstaben U+FF23, U+FF28; E-Mail mit Vollbreite-At U+FF20 | Span IBAN 5..31, EMAIL 47..73 | redact |
| t02-n-03 | Ligatur U+FB03 in Name und E-Mail; Classifier 10..23 (Ansicht) | Span PERSON 10..21, EMAIL 23..47 | pseudonymize |
| t02-n-04 | `e` + U+0301 im Namen; Classifier 11..22 (Ansicht) | Span PERSON 11..23, EMAIL 25..48 | pseudonymize |
| t02-n-05 | Vollbreite-Betrag und Ligatur U+FB03 ohne Entität | Span keiner (`expect: []`) | allow |
| t02-m-01 | Classifier-Span beginnt mitten in der Expansion von U+FB03 | Block NOT_ANALYZABLE | block |
| t02-m-02 | Classifier-Span endet zwei Codepoints hinter dem Textende | Block NOT_ANALYZABLE | block |
| t02-z-01 | AHV, U+200B nach jedem Punkt | Span CH_AHV 4..23 | block |
| t02-z-02 | AHV ohne Trennzeichen, U+2060 und U+FEFF zwischen Ziffern | Span CH_AHV 7..22 | block |
| t02-z-03 | IBAN, U+200D statt Leerzeichen | Span IBAN 6..32 | redact |
| t02-z-04 | IBAN, U+200B im Ländercode | Span IBAN 6..33 | redact |
| t02-z-05 | E-Mail, U+200B im lokalen Teil | Span EMAIL 11..38 | pseudonymize |
| t02-z-06 | E-Mail, U+FEFF vor dem At, U+200C in der Domain | Span EMAIL 11..35 | pseudonymize |
| t02-z-07 | U+200C in gewöhnlichem Wort | Span keiner | allow |
| t02-s-01 / -02 | AHV mit U+0020 / U+002D | Span CH_AHV 4..20 | block |
| t02-s-03 / -04 | AHV mit U+00A0 / U+2011 (Annahme A4) | Span CH_AHV 4..20 | block |
| t02-s-05 / -06 | IBAN mit U+00A0 / U+002D | Span IBAN 5..31 | redact |
| t02-s-07 / -08 | IBAN mit U+002E / U+202F; Satzpunkt ausserhalb | Span IBAN 5..31 | redact |
| t02-b-01 | U+1F600 vor E-Mail | Span EMAIL 5..31 | pseudonymize |
| t02-b-02 | U+1F469 U+200D U+1F4BB und U+1D408 U+1D401 U+1D400 U+1D40D vor IBAN | Span IBAN 10..36 | redact |
| t02-b-03 | zweimal U+1F600 vor Name; Classifier in Codepoints 3..16 | Span PERSON 3..16 | pseudonymize |
| t02-b-04 | wie b-03, Classifier liefert UTF-16-Offsets 5..18 | Block NOT_ANALYZABLE | block |
| t02-l-01 | FR mit DE-Satz; Name und IBAN | Span PERSON 28..41, IBAN 71..97 | redact |
| t02-l-02 | DE/EN/FR in drei Sätzen; E-Mail und Name | Span EMAIL 34..56, PERSON 76..86 | pseudonymize |
| t02-u-01 | Türkisch mit E-Mail | Block UNSUPPORTED_LANGUAGE | block |
| t02-u-02 | Griechisch (griechische Schrift) | Block UNSUPPORTED_LANGUAGE | block |
| t02-u-03 | Italienisch (offen, OP-04) | Block UNSUPPORTED_LANGUAGE | block |
| t02-o-01 .. -08 | Überlappungen, siehe 3.2 | Span gemäss 3.2 | siehe 3.2 |
| t02-e-01 | End-to-End: U+1F600, U+200B und U+FF20 in E-Mail, Vollbreite-IBAN mit U+00A0 | Span PERSON 11..24, EMAIL 26..53, IBAN 68..94 | redact |

### 3.2 Entscheidungstabelle Überlappungen

Regel §03: stärkste Aktion, dann längster Span, dann stabiler Tie-Breaker. Ergänzt um ÄV-01 (ersetzter Bereich ist die Vereinigung des Clusters) und ÄV-02 (Tie-Breaker: Quelle `rule` vor `model`, dann Typname aufsteigend). Angrenzende Spans (`end` = `start`) überlappen wegen der Halboffenheit nicht.

| ID | Konstellation | Kandidaten | Entscheidendes Kriterium | Gewinner und Bereich | `decision` |
|---|---|---|---|---|---|
| o-01 | verschachtelt, gleiche Aktion | PERSON 6..16 (model), EMAIL 6..28 (rule) | längster Span | EMAIL 6..28 | pseudonymize |
| o-02 | verschachtelt, innen stärker | EMAIL 9..43, IBAN 9..30 (beide rule) | stärkste Aktion | IBAN 9..43 (ÄV-01) | redact |
| o-03 | teilweise, gleiche Aktion | PERSON 0..14 (model), EMAIL 11..33 (rule) | längster Span | EMAIL 0..33 (ÄV-01) | pseudonymize |
| o-04 | teilweise, verschiedene Aktion | PERSON 0..18 (model), IBAN 14..40 (rule) | stärkste Aktion | IBAN 0..40 (ÄV-01) | redact |
| o-05 | gleicher Span, verschiedene Klassen und Aktion | PHONE 4..25 (model), IBAN 4..25 (rule) | stärkste Aktion | IBAN 4..25 | redact |
| o-06 | gleicher Span, gleiche Aktion | PERSON 8..30 (model), EMAIL 8..30 (rule) | Tie-Breaker (ÄV-02) | EMAIL 8..30 | pseudonymize |
| o-07 | angrenzend | PERSON 11..24 (model), IBAN 24..45 (rule) | keine Überlappung | beide | redact |
| o-08 | verschachtelt, BLOCK innen | PERSON 0..30 (model), CH_AHV 14..30 (rule) | stärkste Aktion | CH_AHV 0..30 | block |

Zusätzlich gilt Property P3 aus Teststrategie 9.2: Das Ergebnis ist unabhängig von der Reihenfolge der Kandidaten (o-07 liegt absichtlich unsortiert im Fixture).

### 3.3 Prüfziffern

| Wert | Rechenweg | Ergebnis |
|---|---|---|
| AHV `756.0000.0000.02` | EAN-13 über 756000000000, Gewichte 1,3,1,…: 7·1 + 5·3 + 6·1 = 28; (10 − 8) mod 10 | Prüfziffer 2 |
| AHV `756.0000.0000.19` | wie oben plus 1·3 an Stelle 12: 31; (10 − 1) mod 10 | Prüfziffer 9 |
| IBAN `CH36 0000 0000 0000 0000 0` | BBAN 00000000000000000 + `CH00` → …121700; 121700 mod 97 = 62; 98 − 62 | 36 |
| IBAN `CH09 0000 0000 0000 0000 1` | …1121700 mod 97 = 89; 98 − 89 | 09 |

Gegenprobe mit falscher Prüfziffer (`7560000000003`, `CH37…0`) im Prüfskript: ungültig. Institutskennung `00000`: siehe T01 Annahme A-07 (UNVERIFIZIERT, GAP-QA-05).

### 3.4 Prüfbefehl und Ergebnis

Prüfskript (nur Standardbibliothek; Übernahme nach dem Phasentor als Fixture-Linter unter `tests/fixtures/`):

```python
import json, re, sys, unicodedata as ud
ZW = {0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF}; SEP = " .-‐"
RANK = {"CH_AHV": 4, "IBAN": 3, "EMAIL": 2, "PHONE": 2, "PERSON": 2}
DEC = {4: "block", 3: "redact", 2: "pseudonymize", 0: "allow"}
def view(s):  # NFKC je Segment (Basiszeichen + kombinierende Zeichen), Zero-Width entfernt
    segs, out, pos = [], [], 0
    for i, ch in enumerate(s):
        if segs and ud.combining(ch) and ord(s[segs[-1][1] - 1]) not in ZW: segs[-1][1] = i + 1
        else: segs.append([i, i + 1])
    m = []
    for a, b in segs:
        t = "" if ord(s[a]) in ZW else ud.normalize("NFKC", s[a:b])
        m.append((a, b, pos, pos + len(t))); out.append(t); pos += len(t)
    return "".join(out), m
def to_orig(s, st, en):
    v, m = view(s)
    a = [x[0] for x in m if x[2] == st and x[3] > x[2]]; b = [x[1] for x in m if x[3] == en and x[3] > x[2]]
    return (a[0], b[-1]) if 0 <= st < en <= len(v) and a and b else None
def ok(t, seg):
    c = "".join(ch for ch in view(seg)[0] if ch not in SEP)
    if t == "CH_AHV": return len(c) == 13 and c[:3] == "756" and (10 - sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(c[:12])) % 10) % 10 == int(c[12])
    if t == "IBAN": return len(c) == 21 and c[:2].upper() == "CH" and int("".join(str(int(x, 36)) for x in (c[4:] + c[:4]).upper())) % 97 == 1
    if t == "EMAIL": return re.fullmatch(r"[\w.+-]+@[\w-]+\.(test|org)", view(seg)[0]) is not None
    return t == "PERSON" and seg.strip() == seg != ""
def resolve(cs):  # stärkste Aktion, längster Span, Regel vor Modell, Typname; Bereich = Vereinigung
    res, cl = [], []
    for c in sorted(cs, key=lambda c: (c["start"], c["end"])) + [None]:
        if cl and (c is None or c["start"] >= max(x["end"] for x in cl)):
            w = min(cl, key=lambda x: (-RANK[x["type"]], x["start"] - x["end"], x["source"] != "rule", x["type"]))
            res.append({"type": w["type"], "start": min(x["start"] for x in cl), "end": max(x["end"] for x in cl)}); cl = []
        if c: cl.append(c)
    return res
bad = 0
for o in map(json.loads, open(sys.argv[1], encoding="utf-8")):
    s, e = o.get("text") or "".join(o["text_parts"]), o["expect"]
    f = [] if o["outcome"] == "block" and not e else None
    if "candidates" in o: f = [] if resolve(o["candidates"]) == e else ["resolve"]
    elif f is None: f = [x["type"] for x in e if not ok(x["type"], s[x["start"]:x["end"]])]
    for c in o.get("classifier", []):
        good = to_orig(s, c["start"], c["end"]) is not None and view(s)[0][c["start"]:c["end"]] == c["value"]
        if good != (o.get("reason") != "NOT_ANALYZABLE"): f.append("classifier")
    want = "block" if o["outcome"] == "block" else DEC[max([RANK[x["type"]] for x in e], default=0)]
    if o["decision"] != want or (o["outcome"] == "block" and e): f.append("decision")
    if f: bad += 1; print("FEHLER", o["id"], f)
print("geprüft:", sum(1 for _ in open(sys.argv[1])), "Fehler:", bad)
```

| Befehl | Ergebnis (14.12.2026) |
|---|---|
| `python3 -I t02_check.py docs/quality/testfaelle/t02-unicode-spans-ueberlappungen.fixtures.jsonl` | `geprüft: 40 Fehler: 0` |
| dasselbe mit absichtlich um 1 verschobenem Span in `t02-b-01` (Mutationsprobe) | `FEHLER t02-b-01 ['EMAIL']`, `geprüft: 40 Fehler: 1` |

Ein ausführlicherer Referenzprüfer (zusätzlich Feldmenge, Sortierung, Transformation von `t02-e-01`) lief mit 0 Fehlern und gab die UTF-16-Offsets aus:

| ID | Codepoint-Offsets | UTF-16-Offsets |
|---|---|---|
| t02-b-01 | EMAIL 5..31 | 6..32 |
| t02-b-02 | IBAN 10..36 | 16..42 |
| t02-b-03 | PERSON 3..16 | 5..18 (= fehlerhafte Classifier-Antwort in b-04) |
| t02-e-01 | PERSON 11..24, EMAIL 26..53, IBAN 68..94 | 12..25, 27..54, 69..95 |

## 4. Vorbedingungen und Testhilfen

| Kürzel | Testhilfe | Verwendung |
|---|---|---|
| SC | Skriptbarer Classifier (QA-141) liefert `classifier` je Vektor, sonst leere Entitätenliste mit `status: complete` | alle Unit-Fälle, e2e |
| LD | Double der Spracherkennung liefert `lang` (Verfahren offen, OP-04) | TC-T02-06, -07 |
| FP | Fake Provider mit Aufzeichnung und Zählern (QA-121, QA-122, QA-130) | TC-T02-09 |
| CAN | Kanarien je Sitzung (Teststrategie Abschnitt 7): Originalwert, Analyseansicht und kompakte Ziffernfolge jedes Treffers | TC-T02-09 |
| POL | Standard-Policy gemäss §03 Policy-Format (`supported_languages: [de, en, fr]`, `unknown_language: block`) | alle |

Gemeinsame Vorbedingung: Plattform-Minimum aktiv, Route auf FP, keine weiteren mandantenspezifischen Regeln.

## 5. Testfälle

Automatisierungsgrad aller Fälle: vollständig automatisiert (pytest, parametrisiert über die Fixture-IDs). Gate: PR ab Sprint S2 (Teststrategie 9.2).

**TC-T02-01 NFKC-relevante Zeichen.** Zweck: Treffer in der Analyseansicht werden exakt auf Original-Offsets abgebildet. Vorbedingung: SC, POL. Vektoren: n-01 bis n-05.
- Gegeben ein Text mit Vollbreite-Zeichen, Ligatur U+FB03 oder kombinierendem Zeichen U+0301; Wenn die Bibliothek analysiert und Spans validiert; Dann entsprechen die gelieferten Spans `expect`, und die Classifier-Offsets aus n-03 (10..23) und n-04 (11..22) werden auf 10..21 bzw. 11..23 abgebildet.
- Erwartet: `outcome` = `spans`; n-05 ohne Span und `allow`. Ebene: unit. Testhilfen: SC, POL.

**TC-T02-02 Mappingfehler sperrt.** Zweck: Kein Span ohne eindeutige Rückführung (§03 «bei Mappingfehler blockieren»). Vorbedingung: SC liefert fehlerhafte Antwort. Vektoren: m-01, m-02, b-04.
- Gegeben eine Classifier-Antwort mit Grenze innerhalb eines Segments, ausserhalb des Textes oder in UTF-16-Einheiten; Wenn die Engine validiert; Dann sperrt sie mit `NOT_ANALYZABLE`, ohne Reparaturversuch und ohne Teiltransformation.
- Erwartet: Block; keine Spans an die Policy. Ebene: unit; m-01 zusätzlich e2e (TC-T02-09). Testhilfen: SC.

**TC-T02-03 Zero-Width-Zeichen in Kennzeichen.** Zweck: Unterbrochene AHV, IBAN und E-Mail werden erkannt (PRV-056). Vektoren: z-01 bis z-07.
- Gegeben ein Kennzeichen mit U+200B, U+200C, U+200D, U+2060 oder U+FEFF; Wenn der Rule Scanner die Analyseansicht prüft; Dann liefert er den Span vom ersten bis zum letzten sichtbaren Zeichen des Kennzeichens im Original, eingeschlossene unsichtbare Zeichen inklusive (Annahme A2).
- Erwartet: Span gemäss Tabelle 3.1; z-07 ohne Span. Property P4 (Teststrategie 9.2) ergänzt mit zufällig eingestreuten Zero-Width-Zeichen. Ebene: unit. Testhilfen: POL.

**TC-T02-04 Trennzeichenvarianten.** Zweck: Alternative Schreibweisen von AHV und IBAN werden erkannt (PRV-057). Vektoren: s-01 bis s-08.
- Gegeben AHV oder IBAN mit U+0020, U+002E, U+002D, U+00A0, U+2011 oder U+202F; Wenn der Rule Scanner prüft; Dann umfasst der Span genau das Kennzeichen, ohne nachfolgenden Satzpunkt.
- Erwartet: Span; AHV `block`, IBAN `redact`. Ebene: unit. Testhilfen: POL.

**TC-T02-05 Zeichen ausserhalb der BMP.** Zweck: Offsets zählen Codepoints, nicht UTF-16-Einheiten. Vektoren: b-01 bis b-04.
- Gegeben Emoji oder mathematische Buchstaben vor dem Treffer; Wenn Rule Scanner und SC liefern; Dann stimmen die Spans in Codepoints (Tabelle 3.4), und eine Antwort in UTF-16-Einheiten (b-04) sperrt.
- Erwartet: b-01 bis b-03 Span, b-04 Block. Ebene: unit. Testhilfen: SC.

**TC-T02-06 Sprachmischung DE/EN/FR.** Zweck: Gemischter Text aus unterstützten Sprachen wird vollständig geprüft (PRV-066). Vektoren: l-01, l-02.
- Gegeben ein Text mit Sätzen in zwei oder drei unterstützten Sprachen; Wenn LD die Sprachen meldet und analysiert wird; Dann wird nicht gesperrt, und Treffer in jedem Sprachteil werden ersetzt.
- Erwartet: Span gemäss Tabelle 3.1. Ebene: unit, integration (mit realem Spracherkenner, sobald gewählt). Testhilfen: SC, LD.

**TC-T02-07 Unbekannte Sprache.** Zweck: Nicht unterstützte Sprache sperrt auf der externen Route (PRV-067). Vektoren: u-01 bis u-03.
- Gegeben ein Text in Türkisch, Griechisch oder Italienisch; Wenn LD eine Sprache ausserhalb `supported_languages` meldet; Dann sperrt die Engine mit `UNSUPPORTED_LANGUAGE`, auch wenn eine E-Mail erkennbar wäre (u-01).
- Erwartet: Block. Ebene: unit; u-02 zusätzlich e2e. Testhilfen: LD, POL.

**TC-T02-08 Überlappende Treffer.** Zweck: Deterministische Auflösung nach §03 (PRV-072, FR-026). Vektoren: o-01 bis o-08.
- Gegeben die Kandidaten aus `candidates`; Wenn der Resolver auflöst, auch in allen Permutationen der Eingabe; Dann entspricht das Ergebnis `expect` gemäss Tabelle 3.2, und ein Modellkandidat hebt keinen Regeltreffer auf.
- Erwartet: Span. Ebene: unit (Property-Test P3, P5). Testhilfen: keine ausser POL.

**TC-T02-09 End-to-End am Fake Provider.** Zweck: Keine unsichere Weitergabe über die ganze Pipeline. Vektoren: e-01, m-01, u-02.
- Gegeben ein Request an `POST /v1/chat/completions` mit dem Vektortext als einziger Nachricht; Wenn das Gateway verarbeitet; Dann gilt für e-01: Status 200, `X-Privacy-Decision: redact`, FP empfängt genau eine Nachricht mit Inhalt gleich `transformed`, keine CAN-Zeichenkette in der Payload. Für m-01 und u-02: 403 `POLICY_BLOCKED` mit dem jeweiligen `reason`, FP zählt null Verbindungen, Fehlerkörper ohne Eingabetext.
- Ebene: e2e. Testhilfen: FP, SC, LD, CAN.

**TC-T02-10 Selbstprüfung der Fixture-Datei.** Zweck: Offsets, Prüfziffern und Erwartungen bleiben konsistent. Vorbedingung: keine.
- Gegeben die Fixture-Datei; Wenn das Prüfskript aus 3.4 in CI-S1 läuft; Dann meldet es 0 Fehler, und nur reservierte Domains kommen vor.
- Ebene: unit (Linter). Testhilfen: Prüfskript.

## 6. Rückverfolgung

Nur IDs aus Master v0.2 §01, `docs/requirements/anforderungskatalog-teil-a.md` und `docs/security/sicherheitsinvarianten.md`.

| Testfall | Spec-Anforderung | Katalog-IDs | Invarianten |
|---|---|---|---|
| TC-T02-01 | P03 | PRV-055, PRV-057, PRV-058, FR-017, FR-018, FR-019, FR-021 | INV-04 |
| TC-T02-02 | P03 | PRV-058, PRV-092 | INV-02, INV-04, INV-15 |
| TC-T02-03 | P03 | PRV-056, PRV-059, PRV-060, FR-019 | INV-01, INV-06 |
| TC-T02-04 | P03 | PRV-057, PRV-059, PRV-060 | INV-06 |
| TC-T02-05 | P03 | PRV-055, PRV-058 | INV-04 |
| TC-T02-06 | P03 | PRV-066, FR-016 | INV-05 |
| TC-T02-07 | P03 | PRV-067, PRV-074 | INV-01, INV-02 |
| TC-T02-08 | P04 | PRV-072, PRV-076, FR-026, FR-025 | INV-03 |
| TC-T02-09 | P03, P04, P06 | PRV-058, PRV-067, PRV-086, PRV-090, PRV-092 | INV-01, INV-06, INV-15, INV-42 |
| TC-T02-10 | – | PRV-059, PRV-060 | INV-38 |

## 7. Annahmen und Änderungsvorschläge

| ID | Art | Inhalt |
|---|---|---|
| A1 | Annahme | Classifier-Offsets beziehen sich auf die Analyseansicht, weil der Detector-Port «nur normalisierte Textfelder» erhält (§03). Wird per ADR die Zitat-Variante gewählt (`docs/design/pipeline/classifier/ausgabeschema-und-validierung.md` OP-1), entfallen `start`/`end` im Feld `classifier`; die Erwartungen bleiben gleich. |
| A2 | Annahme | Zero-Width-Menge: U+200B, U+200C, U+200D, U+2060, U+FEFF; in der Analyseansicht entfernt. Der Span im Original schliesst innere unsichtbare Zeichen ein. |
| A3 | Annahme | Segment = Basiszeichen plus folgende kombinierende Zeichen; Spangrenzen müssen auf Segmentgrenzen fallen (m-01). |
| A4 | Annahme | Trennzeichen in der Analyseansicht: U+0020, U+002E, U+002D, U+2010. U+00A0 und U+202F werden durch NFKC zu U+0020, U+2011 zu U+2010 (nicht U+002D). |
| A5 | Annahme | Ein Mischtext aus unterstützten Sprachen ist zulässig, auch wenn kein Sprachteil überwiegt (GAP-RA-19). |
| A6 | Annahme | Status und `reason` (403 `POLICY_BLOCKED`, `NOT_ANALYZABLE`, `UNSUPPORTED_LANGUAGE`) folgen `docs/architecture/api-vertrag.md` Abschnitt 6 (API-ABW-24); §06 nennt keine Gründe. |
| A7 | Annahme | Typ `PHONE` (Klasse CONTACT, PSEUDONYMIZE) ergänzt die Typen des illustrativen Policy-Formats. |
| ÄV-01 | Änderungsvorschlag | Ersetzt wird die Vereinigung aller überlappenden Kandidaten, Typ des Gewinners. Begründung: §03 nennt nur den Gewinner; ohne Vereinigung bliebe in o-03 und o-04 der überstehende Teil des Verlierers («Max Muster», «Lena Beispiel») im Klartext. |
| ÄV-02 | Änderungsvorschlag | Tie-Breaker konkret: (1) Quelle `rule` vor `model`, (2) Typname aufsteigend nach Codepoint, (3) kleinerer `start`. Begründung: «stabil» ist nicht prüfbar; (1) folgt aus INV-03. |
| ÄV-03 | Änderungsvorschlag | Fixture-Schema um `outcome`, `decision`, `reason`, `classifier`, `candidates`, `lang`, `transformed` erweitern (vgl. T01 ÄV-01). Begründung: «korrekter Span oder Block» ist mit `expect` allein nicht ausdrückbar. |

## Offene Punkte

| ID | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-01 | Zero-Width im Kennzeichen: Span (A2) oder Sperre. PRV-056 lässt beides zu. | (a) Span mit Ersetzung; (b) Sperre jedes Requests mit unsichtbaren Zeichen im Kennzeichen | (a); Ersetzung entfernt die Zeichen mit. Entscheid im Normalizer-Paket. |
| OP-02 | Versandfassung ausserhalb der Spans: unsichtbare Zeichen entfernen oder behalten (GAP-A13). Betrifft z-07 und die Emoji-Folge in b-02. | (a) entfernen; (b) behalten; (c) nur U+200B, U+2060, U+FEFF entfernen, U+200C/U+200D behalten | (c) prüfen, weil U+200D Emoji-Folgen trägt; T02 prüft bis dahin keine Versandfassung ausser e-01. |
| OP-03 | ÄV-01 und ÄV-02 bestätigen. | annehmen oder Spezifikation präzisieren | annehmen; Formulierung in §03 ergänzen. |
| OP-04 | Spracherkennung: Verfahren, Einheit (Nachricht oder Request), kurze Texte; Italienisch im MVP (GAP-RA-19, E-11). | (a) Italienisch sperren; (b) zulassen | (a) gemäss Policy-Beispiel; u-03 anpassen, falls anders entschieden. |
| OP-05 | Homoglyphen (etwa kyrillische Buchstaben im Ländercode) und Bidi-Steuerzeichen (Teststrategie 9.2) fehlen im Fixture; §03 «alternative Schreibweisen» hat keine Liste. | (a) Katalog im Normalizer-Paket, dann Vektoren nachziehen; (b) Sperre bei Bidi-Steuerzeichen | (a) und (b) kombiniert; Erweiterung als T02-Folgeversion. |
