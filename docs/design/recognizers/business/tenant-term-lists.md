# Mandantenspezifische Begriffslisten (Wörterbuch-Recognizer CONFIDENTIAL)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 (Datenklassen, Detektion, Verarbeitungsstrategie, Überlappungsregel, Fail closed), §04 (Audit und Fehler), §05 (Tenant Enforcement), §10 (T02, T05, T08); Charter §10, §11

Dateien dieses Pakets:

- Testvektoren: `tests/fixtures/recognizers/business/tenant-term-lists.jsonl` (52 Zeilen)
- Referenzprüfer: `spikes/recognizers/business/tenant-term-lists/reference.py` (nur Standardbibliothek)

## 1. Definition

| Merkmal | Festlegung |
|---|---|
| Zweck | Erkennt Begriffe, die ein Mandant als vertraulich hinterlegt: Kundennamen, Projekt- und Codenamen, Produktcodes, interne Nummern |
| Datenklasse | `CONFIDENTIAL` (Master v0.2 §03: «interne Projektcodes, Geschäftsgeheimnisse, kundenspezifische Muster»; Detektion: «Wörterbücher und mandantenspezifische Regeln») |
| Treffertyp | `CONFIDENTIAL`, Regelkennung `tenant_term` |
| Quelle der Liste | Control Plane des Mandanten, versioniert wie die Policy; die aktive Policy-Version verweist auf genau eine Listenversion |
| Abgrenzung | Frei konfigurierbare Muster (Regex) und Ausnahmelisten sind eigene Arbeitspakete dieses Teilbereichs. Unscharfe Suche (Tippfehler) ist nicht Teil dieses Entwurfs |

**Annahme A1:** Pro Mandant und Policy-Version ist höchstens eine Begriffsliste aktiv. Mehrere Listen (zum Beispiel je Team) werden beim Bau zu einer Listenversion zusammengeführt.

## 2. Formate und Schreibvarianten

Ein Begriff ist eine Zeichenkette aus einem oder mehreren Wörtern. Alle unten genannten Varianten treffen denselben Listeneintrag.

| Variante | Beispiel (Liste → Text) | Regel |
|---|---|---|
| Gross-/Kleinschreibung | `Silberdistel` → `SILBERDISTEL`, `silberdistel` | N4 |
| Umlaut-Umschrift | `Bärenklau Logistik` → `Baerenklau Logistik` | N5 |
| Diakritika | `Café Lindenblüte` → `Cafe Lindenbluete`, `CAFÉ LINDENBLÜTE` | N5 |
| Zerlegte Zeichen (NFD) | `ä` als `a` + U+0308 | N2 |
| Vollbreite und Kompatibilitätszeichen | `ＺＱＶ－８８４２` → `ZQV-8842` | N2 |
| Verwechselbare Zeichen | kyrillisches `е` in `Silbеrdistеl`, kyrillisches `Ѕ` in `ЅILBERDISTEL` | N3 |
| Unsichtbare Zeichen | `Silber`+ZWSP+`distel`, weiches Trennzeichen, Richtungssteuerzeichen, Tag-Zeichen, Hangul-Füllzeichen, Variantenselektor U+FE0F | N1, N2 |
| Trennzeichen | `ZQV-8842` → `zqv 8842`, `ZQV_8842`, `ZQV8842`; `Projekt Kolibri Nord` → `Projekt-Kolibri–Nord`, 40 Leerzeichen, Zeilenumbruch | N6, M3 |

### 2.1 Synthetische Testlisten

Erfunden, ohne Bezug zu realen Organisationen. Der Referenzprüfer enthält dieselben Listen.

| Mandant | Begriffe |
|---|---|
| `tenant-a` | `Silberdistel`, `Projekt Kolibri Nord`, `Kolibri Nord`, `Nord Delta 9`, `Bärenklau Logistik`, `Café Lindenblüte`, `ZQV-8842`, `48213907`, `Zedernhain` |
| `tenant-b` | `Wolkenbruch Consulting`, `Eisvogel 3000` |
| `tenant-c` | `Kolibri Nord`, `Nord Delta 9`, `Delta 9` (nur für den Überlappungsfall M5, Vektor 052) |

## 3. Prüfziffernverfahren

Keines. Listenbegriffe sind frei gewählte Namen und Codes ohne gemeinsame Struktur. Ein Treffer ist durch die Liste selbst belegt; eine Plausibilitätsprüfung wie bei IBAN oder AHV ist weder möglich noch nötig. Codes mit eigener Prüfziffer gehören in die Erkennung frei konfigurierbarer Muster.

## 4. Normalisierung (Analyseansicht «Vergleichsschlüssel»)

Text und Listenbegriffe durchlaufen dieselbe Funktion. Sie arbeitet in einem Durchgang über das Original und führt zu jedem Zeichen des Vergleichsschlüssels die Original-Offsets `[start, end)` mit (Master v0.2 §03 Detektion: separate Analyseansicht mit Offset-Mapping). Die Reihenfolge ist verbindlich.

| Nr. | Regel |
|---|---|
| N1 | Unsichtbare Zeichen werden entfernt: alle Formatzeichen der Unicode-Kategorie Cf (unter anderem U+00AD, U+180E, U+200B–U+200F, U+202A–U+202E, U+2060–U+2064, U+2066–U+2069, U+FEFF, Tag-Zeichen U+E0001 und U+E0020–U+E007F) sowie die Hangul-Füllzeichen U+115F, U+1160, U+3164, U+FFA0. Umsetzung D1 (ADR-015 N2): Hangul-Füllzeichen und Steuerzeichen ausser Tabulator, Zeilenvorschub und Wagenrücklauf werden in mehreren Lesarten gelesen (entfernt, als Leerzeichen, je Stelle nach Schreibung und in wechselnden Kombinationen; U+000B, U+000C, U+001C bis U+001F und NEL im Text selbst als Zeilen- oder Feldgrenze); ein Treffer in einer Lesart zählt. «Projekt» U+3164 «Phoenix» trifft so den Begriff «Projekt Phoenix», und «Sil» U+001F «berdistel» trifft «Silberdistel». Einen Begriff, den der Normalizer ablehnt (zum Beispiel mit zwei Variantenselektoren), weist schon die Prüfung der Policy ab (`INVALID_CUSTOM_TERM`, vgl. T8). Die verbindliche Tabelle und Risikomerker soll das geplante Paket «Zeichen ohne Breite» des Teilbereichs Umgehungen liefern (Stand Prüfung: noch nicht vorhanden); dieser Recognizer übernimmt dessen Tabelle bei Abweichung |
| N2 | Cluster aus Grundzeichen und folgenden Zeichen der Kategorie M (Kombinations-, Abstands- und umschliessende Zeichen, also auch U+034F und die Variantenselektoren U+FE00–U+FE0F, U+E0100–U+E01EF) werden einzeln nach NFKC normalisiert. Mehr als 32 solche Zeichen nach einem Grundzeichen: Feld nicht sicher analysierbar, BLOCK (`COMBINING_RUN_LIMIT`) |
| N3 | Verwechselbare kyrillische und griechische Buchstaben werden auf lateinische abgebildet (gleiche Kurztabelle wie `spikes/local-ai/harness/rules.py`). Die Tabelle wird vor und nach dem Casefolding (N4) angewendet; so treffen auch Grossbuchstaben, deren Kleinform in der Tabelle steht (`Ѕ`, `І`, `Ј`) |
| N4 | Unicode-Casefolding (`str.casefold`), also auch `U+00DF` (Eszett) → `ss` und `İ` → `i` + U+0307 |
| N5 | Nach dem Casefolding: `ä`→`ae`, `ö`→`oe`, `ü`→`ue`, `æ`→`ae`, `œ`→`oe`, `ø`→`o`, `đ`→`d`, `ł`→`l`, `ħ`→`h`, `ı`→`i`, typografische Apostrophe → `'`. Übrige Zeichen: NFD, Zeichen der Kategorie M entfernen (`é`→`e`, `ç`→`c`, `ñ`→`n`) |
| N6 | Trennzeichen (Leerraum gemäss `str.isspace`, Bindestriche U+002D, U+2010–U+2015, U+2212, U+FE58, U+FE63, U+FF0D, Unterstrich) erscheinen nicht im Schlüssel. Pro Schlüsselzeichen wird vermerkt, ob davor ein Trennzeichen stand |
| N7 | Jedes Schlüsselzeichen verweist auf den vollständigen Original-Cluster. Treffer `[s, e)` im Schlüssel ergibt im Original `[start(s), end(e-1))`. Ist das Ergebnis leer oder nicht monoton: BLOCK (Mappingfehler, Master v0.2 §03) |
| N8 | Harte Länge: höchstens 65'536 Codepoints je Textfeld (Annahme A2, abgeleitet aus Bodylimit 64 KiB, Master v0.2 §02). Längere Felder: BLOCK (`TEXT_TOO_LONG`), nie abschneiden |
| N9 | Rohwerte, Schlüssel und Analyseansicht existieren nur im Arbeitsspeicher der Anfrage |

Begründung für N5 (ä → ae statt ä → a): Im Deutschen ist `ae` die gültige Ersatzschreibung, die Nutzer bei fehlender Tastatur tatsächlich verwenden. Beide Seiten werden gleich gefaltet, daher trifft `Bärenklau` auch `Baerenklau`. Die Kehrseite (weggelassener Umlaut `Barenklau`) steht unter Grenze G2.

## 5. Erkennungsverfahren

### 5.1 Abgleich (Regeln M1–M8)

| Nr. | Regel |
|---|---|
| M1 | Alle Listenbegriffe werden als Vergleichsschlüssel in einen Aho-Corasick-Automaten (Trie mit Fehlerverweisen und Ausgabeverweisen) eingefügt. Der Text wird in einem Durchgang über den Vergleichsschlüssel abgesucht |
| M2 | Wortgrenze zwischen Schlüsselposition `p-1` und `p`: Textanfang oder -ende, ein Trennzeichen dazwischen, oder eines der beiden Zeichen ist kein Buchstabe und keine Ziffer (`str.isalnum`). Ein Treffer zählt nur mit Wortgrenze am Anfang und am Ende. Folge: `XZQV-88421` und `Silberdisteln` treffen nicht |
| M3 | Trennzeichen sind beidseitig optional: `Projekt Kolibri Nord` trifft `ProjektKolibriNord`, `Projekt-Kolibri–Nord` und Läufe beliebiger Länge. Umgekehrt trifft `Silberdistel` auch `Silber Distel` (siehe Fehlalarm F3) |
| M4 | Satzzeichen ausserhalb von N6 bleiben im Schlüssel und trennen Wörter (`4821, 3907` trifft `48213907` nicht) |
| M5 | Pro Endposition wird zunächst nur der längste Treffer mit gültiger Anfangsgrenze ausgegeben. Verliert er in M6 und ist sein letztes Zeichen noch frei, wird der nächstkürzere gültige Treffer mit gleichem Ende nachgereicht (Ausgabekette, höchstens 98 Schritte je Endposition). Das Ergebnis ist identisch mit der Auswahl nach M6 über alle Treffer; der Referenzprüfer vergleicht das mit 300 Zufallsfällen gegen eine naive Suche. Beispiel: Vektor 052 |
| M6 | Überlappung (konsistent mit Master v0.2 §03: «stärkste Aktion, dann längster Span, stabiler Tie-Breaker»): Alle Treffer dieses Recognizers haben dieselbe Aktion BLOCK, also entscheidet der längere Span; bei gleicher Länge gewinnt der frühere Anfang. Beispiel: `Kolibri Nord Delta 9` → `Kolibri Nord` (Vektor 008); steht zusätzlich `Delta 9` in der Liste, trifft auch dieser (Vektor 052). Überlappungen mit anderen Recognizern löst die Engine nach derselben Regel |
| M7 | Ergebnis je Treffer: `type=CONFIDENTIAL`, `start`, `end` (Codepoints im Original, halboffen), `rule=tenant_term`. Kein Begriffstext, keine Listenposition, keine Begriffskennung |
| M8 | Das lokale Modell kann einen Listentreffer nicht aufheben (Master v0.2 §03 Verarbeitungsstrategie 3). Der Recognizer läuft im Rule Scanner, auch in der erneuten Egress-Prüfung und in der Antwortprüfung |

```mermaid
flowchart LR
  T[Textfeld] --> N[Vergleichsschlüssel N1-N8 mit Offset-Map]
  P[Policy-Version] --> V[Listenverweis tenant_id + Listenversion]
  V --> C{Automat im Cache?}
  C -- nein --> B[Laden, prüfen T4/T5, bauen]
  B -- Fehler --> X[BLOCK fail closed]
  C -- ja --> A[Aho-Corasick-Durchgang M1-M5]
  B --> A
  N --> A
  A --> R[Überlappung M6, Rückabbildung N7]
  R --> E[Treffer CONFIDENTIAL an Policy Engine]
```

### 5.2 Laufzeit

| Schritt | Aufwand | Begründung |
|---|---|---|
| Normalisierung | O(n) | Ein Durchgang; je Cluster höchstens 33 Codepoints (N2); NFKC dehnt ein Zeichen um höchstens 18 Zeichen (U+FDFA), konstanter Faktor |
| Automatendurchgang | O(m) für Schlüssellänge m | Klassisches Aho-Corasick: Fehlerverweise werden amortisiert höchstens so oft verfolgt, wie die Tiefe vorher zunahm |
| Trefferausgabe | O(z) beziehungsweise O(m · (L_max − L_min + 1)) im schlimmsten Fall | Ausgabeverweise führen nur über Knoten mit Begriffsende. Die Kette wird nur bei Wortgrenze am Ende betreten und bricht beim ersten gültigen Treffer ab; ihre Länge ist durch die Anzahl verschiedener Begriffslängen begrenzt (höchstens 98) |
| Überlappungsauflösung | O(z · L_max) | Höchstens ein Kandidat pro Endposition und Kettenschritt (M5), Fächer je Begriffslänge (höchstens 100), Belegungsfeld über dem Schlüssel. Jedes Fach besteht aus höchstens 98 bereits sortierten Teilfolgen; die Sortierung je Fach ist damit praktisch linear (Timsort verschmilzt vorsortierte Läufe) |

Die Laufzeit hängt von der Textlänge und der Trefferzahl ab, nicht von der Anzahl Begriffe. Die Listengrösse wirkt nur auf die Bauzeit (O(Summe der Schlüssellängen)) und den Speicher.

### 5.3 Linearität je «Muster»

Der Recognizer verwendet keine regulären Ausdrücke. Die einzelnen Bausteine und ihre Begründung:

| Baustein | Warum linear |
|---|---|
| Cluster-Bildung (Grundzeichen + Zeichen der Kategorie M) | Einfache Schleife ohne Rücksprung; Lauf hart begrenzt auf 32 (N2) |
| NFKC, Casefolding, NFD je Cluster | Eingabe je Aufruf höchstens 33 Codepoints; kanonische Umordnung damit konstant |
| Trennzeichen- und Wortgrenzenmerker | Ein Merker pro Schlüsselzeichen, einmalig berechnet |
| Automat | Deterministischer Zustandsautomat, kein Backtracking; keine Quantoren |
| Begriffsprüfung beim Bau | Jede Prüfung ein Durchgang über höchstens 200 Codepoints (T4) |

## 6. Mandantentrennung

| Nr. | Regel |
|---|---|
| T1 | Ein Automat gehört genau einem Paar (`tenant_id`, `list_version`). Er wird nie zwischen Mandanten geteilt, auch nicht bei identischem Listeninhalt |
| T2 | Cache-Schlüssel ist das Tupel (`tenant_id`, `list_version`). `tenant_id` stammt aus dem serverseitigen Mandantenkontext (Master v0.2 §05), nie aus Client-Headern. Fehlt ein Teil des Schlüssels: BLOCK (`CACHE_KEY_INCOMPLETE`) |
| T3 | Der Automat speichert seine `tenant_id`. `scan` vergleicht sie mit dem Anfragekontext; Abweichung: BLOCK (`TENANT_MISMATCH`). Zweite Verteidigungslinie neben RLS |
| T4 | Bau: Liste aus der mandantengebundenen Tabelle unter RLS laden, jeden Begriff nach N1–N6 normalisieren, prüfen (T5), Duplikate nach Normalisierung zusammenführen, nach Schlüssel sortiert einfügen. Trennzeichen am Anfang und Ende eines Begriffs werden entfernt. Ein einziger ungültiger Begriff verwirft die ganze Listenversion |
| T5 | Limits (Annahme A3, nach Messung im Pilot anpassen): höchstens 50'000 Begriffe je Listenversion; Summe der Schlüssellängen höchstens 1'000'000; Rohbegriff höchstens 200 Codepoints und höchstens 10 Wörter; Schlüssel mindestens 3 und höchstens 100 Codepoints; reine Ziffernbegriffe mindestens 6 Ziffern; erstes und letztes Schlüsselzeichen Buchstabe oder Ziffer; im Inneren nur Buchstaben, Ziffern und `& . ' + /`; keine Steuerzeichen |
| T6 | Fail closed: Verweist die aktive Policy auf eine Liste, die fehlt, nicht ladbar oder ungültig ist, wird jede Anfrage dieses Mandanten gesperrt (`POLICY_BLOCKED`, 403, analog «Keine wirksame Policy» im Fehlerkatalog). Verweist die Policy auf keine Liste, ist der Recognizer inaktiv; das ist kein Fehler |
| T7 | Kein Listeninhalt in Logs, Traces, Metriken, Fehlermeldungen, Audit oder Antworten. Erlaubt sind `tenant_id`, `list_version`, Anzahl Begriffe, Anzahl Treffer, Fehlercode und bei Bauvalidierung die Listenposition (Index) des ungültigen Begriffs. Im Audit erscheinen Treffer nur als Zähler unter `CONFIDENTIAL` (Audit-Entwurf, Regel 14) |
| T8 | Die Control Plane prüft eine neue Listenversion vor der Aktivierung mit derselben Funktion wie die Laufzeit. Die Fehlermeldung an den Policy-Admin nennt Index und Fehlercode, nicht den Begriff (der Admin kennt seine Eingabe) |
| T9 | Verdrängung aus dem Cache: Versionen, auf die keine aktive Policy mehr verweist, werden entfernt. Bei Mandantensperre oder -löschung werden alle Automaten des Mandanten sofort verworfen |

**Änderungsvorschlag ÄV1:** Master v0.2 §05 führt keine Tabelle für Begriffslisten. Vorschlag: `term_lists (tenant_id, id, version, created_by, created_at, term_count)` und `term_list_entries (tenant_id, list_id, version, position, term)` mit zusammengesetzten Fremdschlüsseln, RLS `ENABLE` und `FORCE`. Begründung: Die Begriffe sind Konfiguration des Mandanten, keine Textpayloads aus Anfragen, und müssen über Neustarts erhalten bleiben. Die Spalte `term` ist vertraulich und wird nicht exportiert, nicht in `admin_events` und nicht in Backups ohne Verschlüsselung geführt.

## 7. Kontextwörter DE/FR/IT/EN

Kontextwörter haben keinen Einfluss auf die Entscheidung: Ein Listentreffer sperrt unabhängig vom Umfeld. Die Wörter dienen nur dem Aufbau des Goldsets und als Hinweis für den lokalen Klassifikator auf vertrauliche Begriffe, die nicht in der Liste stehen.

| Sprache | Kontextwörter |
|---|---|
| DE | Projekt, Codename, Kunde, Mandant, Auftrag, Produktcode, Artikelnummer, intern, vertraulich |
| FR | projet, nom de code, client, mandant, commande, code produit, interne, confidentiel |
| IT | progetto, nome in codice, cliente, mandante, commessa, codice prodotto, interno, riservato |
| EN | project, codename, client, customer, engagement, product code, internal, confidential |

## 8. Fehlalarm-Risiken

| Nr. | Risiko | Beispiel | Gegenmassnahme |
|---|---|---|---|
| F1 | Begriff ist ein Alltagswort | Kundenname `Kolibri` sperrt jede Erwähnung des Vogels | Mehrwortbegriffe bevorzugen; Warnhinweis bei der Erfassung (Offener Punkt OP2); Ausnahmeliste (eigenes Paket) |
| F2 | Kurze Codes und Zahlen | `ABC`, `123456` erscheinen zufällig | Mindestlängen T5; Ziffernbegriffe mindestens 6 Stellen |
| F3 | Optionale Trennzeichen verbinden Wörter | `Silber Distel` trifft `Silberdistel` (Vektor 033); ebenso gesperrte Schreibung `Z e d e r n h a i n` und Zifferngruppen wie `48 21 39 07` für `48213907` | Bewusst in Kauf genommen, weil sonst `Silber distel` als Umgehung wirkt |
| F4 | Umlautfaltung verbindet echte Wörter | Begriff `Baer` trifft `Bär` | Gewollt; wirkt nur bei Begriffen, deren Schreibung tatsächlich mehrdeutig ist |
| F5 | Treffer in Adressen und URLs | `silberdistel@example.test` (Vektor 032) | Gewollt: Der Begriff wäre sonst über Adressen umgehbar |
| F6 | Folge für Nutzer | Jeder Treffer sperrt die ganze Anfrage (BLOCK) | Oberfläche nennt die Kategorie «Vertraulicher Begriff», nie den Begriff selbst |

## 9. Standard-Policy-Aktion

| Datenklasse (Master v0.2 §03) | Standard | Abweichung durch Mandant |
|---|---|---|
| `CONFIDENTIAL` | BLOCK bei Treffer | Annahme A5: Der Mandant kann in seiner Policy-Regel für diese Liste REDACT wählen, sofern die Plattform-Mindestregeln es zulassen; die Spezifikation regelt das nicht ausdrücklich. Lockerung unter BLOCK nur mit Vier-Augen-Freigabe (Master v0.2 §03 Policy-Format) |

Fehlerfälle dieses Recognizers (T6, N2, N7, N8, T3) führen immer zu BLOCK, unabhängig von der gewählten Aktion.

**Annahme A4:** Für Demo D1 (Charter §13, «eigene Begriffe der Richtlinie») genügt eine Liste je Richtlinie mit Aktion BLOCK; die Variante REDACT ist nicht Teil des Demos.

## 10. Bekannte Grenzen

| Nr. | Grenze | Vektor |
|---|---|---|
| G1 | Keine unscharfe Suche: Tippfehler, Leetspeak (`S1lberdistel`), Abkürzungen und Übersetzungen werden nicht erkannt | 043 |
| G2 | Weggelassener Umlaut (`Barenklau` für `Bärenklau`) trifft nicht. Mandant kann die Variante als eigenen Begriff erfassen | 042 |
| G3 | Die Verwechslungstabelle ist kurz (Kyrillisch/Griechisch, 36 Zeichen). Griechisches Zeta `Ζ` und viele weitere bleiben unerkannt; eine geprüfte Confusables-Quelle ist nötig | 041 |
| G4 | Zeichen ohne Breite zwischen zwei Wörtern gelten nicht als Wortgrenze: `Projekt`+ZWSP+`Alpha` trifft den Begriff `Alpha` nicht. Steuerzeichen und Hangul-Füllzeichen gelten im D1 dagegen auch als Leerzeichen (N1, ADR-015 N2): `Projekt`+U+3164+`Alpha` trifft `Alpha` | – |
| G5 | Schriften ohne Leerzeichen (Chinesisch, Japanisch, Thai) liefern kaum Wortgrenzen; Begriffe in solchen Texten werden meist nicht erkannt | – |
| G6 | Kodierte Inhalte (Base64, URL-Kodierung) und über mehrere Nachrichten verteilte Begriffe werden nicht erkannt | – |
| G7 | Span-Genauigkeit bei gleich langer Überlappung: Der nicht überdeckte Rest des verlierenden Begriffs bleibt unmarkiert, sofern kein kürzerer Listenbegriff ihn abdeckt (M5). Wirkt sich nur bei REDACT aus; bei BLOCK wird nichts gesendet | 008, 052 |
| G8 | NFKC-Expansion (z. B. U+FDFA, 18 Zeichen) vergrössert den Schlüssel bis Faktor 18; Laufzeit bleibt linear, gemessen 0.94 s bei 60'000 solchen Zeichen | – |

## 11. Referenzprüfer und Messung

Befehl (ausgeführt am 15.12.2026 nach der Prüferkorrektur, Python 3.13.18, Container mit 4 CPU-Kernen; Suchzeiten der Listengrössen und der Skalierung sind Bestwerte aus drei Läufen, die übrigen Einzelmessungen; keine Lastmessung):

```
python3 spikes/recognizers/business/tenant-term-lists/reference.py
```

Ergebnis (Exit-Code 0; die Zeilen `term_list_unavailable …` und `term_list_invalid …` auf stderr sind erwartete Logmeldungen der Negativtests und enthalten keinen Begriff):

```
vectors: 52
overlap equivalence trials: 300
terms=50 nodes=142 build=0.001s scan50k=0.052s hits=148
terms=5000 nodes=28135 build=0.110s scan50k=0.053s hits=148
terms=20000 nodes=95335 build=0.442s scan50k=0.061s hits=6
a*60000 (no boundary): len=60000 hits=0 t=0.064s
(a*99+' ')*600: len=60000 hits=600 t=0.065s
'a '*30000 (boundary everywhere): len=60000 hits=300 t=0.070s
'- '*30000 (separators only): len=60000 hits=0 t=0.041s
zero-width*60000: len=60000 hits=0 t=0.004s
U+FDFA*60000 (NFKC expansion): len=60000 hits=0 t=0.940s
scaling 'a ': 30k=0.033s 60k=0.070s ratio=2.09
RESULT: OK
```

| Prüfung im Referenzprüfer | Inhalt |
|---|---|
| Vektoren | Alle 52 Zeilen: Typ, Start, Ende exakt; `text_parts` wird verkettet; Mandant aus Tag `tenant:A`/`tenant:B`/`tenant:C` |
| Überlappung | 300 Zufallsfälle: Automat mit Nachreichung (M5) und Auflösung (M6) ergeben dieselben Spans wie eine naive Suche über alle Treffer mit anschliessender Auswahl nach M6 |
| Mandantentrennung | Getrennte Automaten, Cache-Treffer nur bei gleichem Schlüssel, fremder Automat → `TENANT_MISMATCH`, Begriff von A bei B ohne Treffer, fehlende Version und unbekannte Liste → BLOCK, ungültige Liste → BLOCK, Fehlercodes je Limit |
| Kein Listeninhalt | Log-Ausgabe, Ausnahmetexte und Ergebnisse werden auf drei vertrauliche Testwörter durchsucht |
| Messung Listengrösse | 50, 5'000 und 20'000 synthetische Begriffe, gleicher Text mit 50'000 Zeichen. Suchzeit 0.052–0.061 s, unabhängig von der Listengrösse; Abnahme: Zeit(5'000) < 3 × Zeit(50) + 0.05 s |
| Gegnerische Eingaben | Sechs Eingaben mit je mindestens 50'000 Zeichen gegen 98 verschachtelte Begriffe `aaa` bis `a`×100 (schlimmster Fall für Ausgabeketten); Abnahme je Fall < 5 s; Verdopplung der Länge verdoppelt die Zeit (Faktor 2.09, Abnahme < 3) |
| Grenzen | 33 Kombinationszeichen → BLOCK, 65'537 Zeichen → BLOCK |

Die Messwerte stammen aus einem Python-Prototyp und sind nicht auf das Produkt übertragbar. Sie belegen das Skalierungsverhalten, nicht die Produktlatenz.

## 12. Testvektoren

Format gemäss Charter §10 Nr. 7. Offsets wurden vom Generator aus Markierungen im Text berechnet, also unabhängig vom Prüfer. Verteilung nach Tag `kind:`: 20 positiv, 8 negativ (davon 2 Mandantentrennung), 4 Grenzfälle, 17 Umgehungsvarianten (Zero-Width, Richtungssteuerzeichen, Tag- und Füllzeichen, Variantenselektor, Homoglyphen, NFKC, NFD, Diakritika, Trennzeichen, Gross-/Kleinschreibung), 3 bekannte Grenzen. Die Zeilen 044 bis 052 hat der unabhängige Prüfer ergänzt; sie stehen mit JSON-Escapes (`\uXXXX`) in der Datei, damit unsichtbare Steuerzeichen im Repository sichtbar bleiben. Weitere Umgehungen über Trennzeichen und Schreibung sind als `evasion:`-Tags in positiven Zeilen markiert. 41 Zeilen mit Treffern, 11 mit `expect: []`. Alle Daten sind synthetisch; schlüsselartige Zeichenketten kommen nicht vor, `text_parts` wird in Vektor 034 zur Prüfung der Verkettung verwendet.

## 13. Auswirkungen auf das Backlog

| Ticket | Inhalt |
|---|---|
| PRIV-01 | Recognizer `tenant_term` nach M1–M8 und N1–N9 in `packages/privacy`; Vektoren als Unit-Tests übernehmen |
| POL-01 | Policy-Version verweist auf Listenversion; Validierung T5 vor Aktivierung; Vier-Augen-Freigabe bei REDACT |
| DB-01 | Tabellen nach ÄV1 mit RLS; negative Cross-Tenant-Tests (T05) |
| UI-01 | Erfassung der Begriffe mit Fehleranzeige nach Index, Warnung bei kurzen oder alltäglichen Begriffen |
| QA-01 | Goldset mit Begriffen in DE/FR/IT/EN, Messung Fehlalarmrate |

## Offene Punkte

| Nr. | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP1 | Fehlercode bei nicht ladbarer Liste | (a) `POLICY_BLOCKED` 403; (b) `PRIVACY_UNAVAILABLE` 503 bei vorübergehendem Speicherfehler | (a) für fehlende oder ungültige Liste, (b) nur bei Zeitüberschreitung des Speichers; Entscheid mit Fehlerkatalog |
| OP2 | Warnung bei Alltagswörtern | (a) keine; (b) eingebautes Wörterbuch häufiger Wörter DE/FR/IT/EN; (c) Probelauf gegen synthetischen Korpus | (b) als Hinweis, nicht als Sperre; Lizenz des Wörterbuchs prüfen |
| OP3 | Grenzwerte T5 | Werte bestätigen oder je Tarif staffeln | Nach Messung des Speicherbedarfs im Produktcode festlegen |
| OP4 | Confusables-Quelle | eigene Kurztabelle oder Unicode-Confusables-Daten | Gemeinsame Entscheidung mit Paket «Homoglyphen», gilt für alle Recognizer |
| OP5 | Optionale Variante ohne Umlaut (G2) | Faltung ä→a zusätzlich als zweiter Schlüssel | Erst nach Fehlalarmmessung; bis dahin Variante als eigener Begriff |
