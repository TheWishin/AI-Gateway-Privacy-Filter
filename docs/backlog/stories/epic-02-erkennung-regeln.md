# User Stories Epic 02: Erkennung mit deterministischen Regeln

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 P03, §02 Request Lifecycle 2 und 4, §03 «Detektion», §03 «Fail closed», §10 T01/T02, Spec-Ticket PRIV-01 (Regelteil); Anforderungen FR-017 bis FR-020, FR-023, FR-024, PRV-034, PRV-055 bis PRV-063, PRV-068 bis PRV-072; Demo-Schnitt D1 (Team-Charter §13)

## 1. Zweck und Abgrenzung

Dieses Dokument enthält die User Stories für den regelbasierten Teil der Erkennung. Es ist Rohmaterial für den priorisierten Backlog und wiederholt die Spezifikation nicht.

| Im Epic | Nicht im Epic (anderes Epic) |
|---|---|
| Normalisierung, Offset-Mapping, Zero-Width-Zeichen | Lokaler Klassifikator, Namen, Adressen, Hochrisiko-Freitext (Epic Klassifikator) |
| AHV13, IBAN, Karte, E-Mail, Telefon, Secret | Policy-Entscheid, Schwellen, Policy-Version (Epic Policy, POL-01) |
| Begrenzte Verschleierungsprüfung (Base64) | Transformation und Egress-Recheck (PRIV-02) |
| Überlappungsauflösung der Kandidaten | Ergebnisfilter der Modellantwort (PRIV-03) |

Der Rule Scanner liefert Kandidaten. Ob ein Kandidat sperrt, redigiert oder pseudonymisiert wird, entscheidet die Policy Engine (Master v0.2 §03 «Verarbeitungsstrategie» 4).

## 2. Konventionen

1. Offsets sind Unicode-Codepoints, halboffen `[start, end)`, bezogen auf den Originaltext (Master v0.2 §03 «Detector-Port»).
2. Jedes Kriterium hat die Form Gegeben/Wenn/Dann. Kennzeichen: (P) Positivfall, (N) Negativfall, (G) Grenzfall, (F) Fail-closed-Fall.
3. «Sperre» bedeutet: Entscheid BLOCK, keine Verbindung zum Anbieter, kein Originalwert in Fehlertext, Log oder Audit.
4. Beispielwerte sind erfunden und rechnerisch geprüft (Abschnitt 6). Secret-Formate werden nur beschrieben.
5. Grösse: XS (bis 1 Tag), S (bis 3 Tage), M (bis 1 Woche), L (bis 2 Wochen), XL (bis 1 Sprint). Annahme: Richtwerte für eine Person, Schätzung nach Discovery zu bestätigen (Master v0.2 §11).
6. Typnamen: `CH_AHV`, `IBAN`, `EMAIL`, `SECRET` stammen aus dem Policy-Format der Spezifikation. `PHONE` stammt aus der Port-Skizze in `docs/architecture/lokale-ki-architektur.md` §14 (nicht aus der Spezifikation). `CARD` ist eine Annahme; weder Spezifikation noch Port-Skizze nennen dafür einen Typnamen.
8. Spalte «D1»: Zuordnung zum Demo-Schnitt D1 gemäss Team-Charter §13 (Erkennung mit deterministischen Regeln, fail closed). «ja» = Teil von D1; «teilweise» = Kern in D1, Rest später. Annahme: Die Stufe S2 bleibt die Zielstufe für den MVP; D1 zieht die markierten Stories vor.
7. Kandidatenfelder (Annahme, Vertrag in ADR-003 festzulegen): `type`, `start`, `end`, `source` (`rule`), `rule_id`, `validity` (`checksum_valid`, `heuristic`), `confidence`.

## 3. Übersicht

| ID | Titel | Grösse | Stufe | D1 | Abhängig von |
|---|---|---|---|---|---|
| ST-RULE-01 | NFKC-Analyseansicht mit Offset-Mapping | M | S2 | ja | API-01 |
| ST-RULE-02 | Zero-Width- und Trennzeichen | S | S2 | ja | ST-RULE-01 |
| ST-RULE-03 | Mappingfehler führt zur Sperre | S | S2 | ja | ST-RULE-01 |
| ST-RULE-04 | AHV-Nummer (AHV13) | S | S2 | ja | ST-RULE-01, ST-RULE-11 |
| ST-RULE-05 | IBAN mit MOD-97 | M | S2 | ja | ST-RULE-01, ST-RULE-11 |
| ST-RULE-06 | Kartennummer mit Luhn | S | S2 | ja | ST-RULE-01, ST-RULE-11 |
| ST-RULE-07 | E-Mail-Adresse | S | S2 | ja | ST-RULE-01, ST-RULE-02 |
| ST-RULE-08 | Telefonnummer mit Länderkontext | M | S2 | ja | ST-RULE-01 |
| ST-RULE-09 | Secret mit bekanntem Präfix | M | S2 | ja | ST-RULE-01 |
| ST-RULE-10 | Secret über Entropieheuristik | M | S2 | teilweise | ST-RULE-09 |
| ST-RULE-11 | Heuristischer Treffer bei ungültiger Prüfziffer | S | S2 | ja | ST-RULE-01 |
| ST-RULE-12 | Begrenzte Base64-Prüfung | M | S2 | teilweise | ST-RULE-04 bis ST-RULE-10 |
| ST-RULE-13 | Nicht analysierbare kodierte Inhalte sperren | S | S2 | ja | ST-RULE-12 |
| ST-RULE-14 | Deterministische Überlappungsauflösung | M | S2 | ja | ST-RULE-04 bis ST-RULE-10 |
| ST-RULE-15 | Scanner läuft immer, lokal und fail-closed | S | S2 | ja | ST-RULE-01 |
| ST-RULE-16 | Testvektoren und Recall-Nachweis Regelteil | M | S2 (Nachweis am Fake Provider S3) | teilweise (Vektoren ja, Holdout-Messung nein) | alle, PRIV-02 |

## 4. Stories

### ST-RULE-01 NFKC-Analyseansicht mit Offset-Mapping

Als Datenschutzverantwortliche möchte ich, dass Regeln auf einer normalisierten Ansicht des Texts prüfen und jeden Treffer auf das Original zurückführen, damit abweichende Schreibweisen die Erkennung nicht umgehen und die Transformation die richtigen Zeichen ersetzt.

Quelle: P03; §02 Lifecycle 2; §03 Detektion (1. Punkt); PRV-055; T02; PRIV-01 · Abhängigkeiten: API-01 · Grösse: M · Stufe: S2

1. (P) Gegeben der Text `ﬁx: 756.1234.5678.97` (erstes Zeichen U+FB01, Länge 20). Wenn der Scanner läuft. Dann liegt der AHV-Treffer in der Analyseansicht bei `[5, 21)` und im Original bei `[4, 20)`, und der Originalausschnitt lautet `756.1234.5678.97`.
2. (P) Gegeben eine AHV-Nummer in Vollbreitenziffern (U+FF10 bis U+FF19, Trennzeichen U+FF0E). Wenn der Scanner läuft. Dann entsteht derselbe Treffertyp wie bei ASCII-Schreibweise, mit Originaloffsets auf die Vollbreitenzeichen.
3. (N) Gegeben ein reiner ASCII-Text ohne Kennzeichen. Wenn normalisiert wird. Dann ist die Analyseansicht identisch mit dem Original und es entsteht kein Treffer.
4. (G) Gegeben ein Text, dessen Normalisierung die Länge verändert. Wenn das Original transformiert wird. Dann wird ausschliesslich das Original anhand der Originaloffsets verändert; die Analyseansicht verlässt die Engine nie.

### ST-RULE-02 Zero-Width- und Trennzeichen

Als Datenschutzverantwortliche möchte ich, dass unsichtbare Zeichen und übliche Trennzeichen in Kennzeichen erkannt werden, damit ein zerstückelter Wert nicht ungeprüft weitergeht.

Quelle: P03; §03 Detektion (1. Punkt, «alternative Schreibweisen»); PRV-056, PRV-057; T02 · Abhängigkeiten: ST-RULE-01 · Grösse: S · Stufe: S2

1. (P) Gegeben `demo@exam<U+200B>ple.test`. Wenn der Scanner läuft. Dann entsteht ein `EMAIL`-Treffer, dessen Originalspan das Zero-Width-Zeichen einschliesst.
2. (P) Gegeben die IBAN `CH36 0000 0000 0000 0000 0` einmal mit Leerzeichen, einmal ohne, einmal mit geschütztem Leerzeichen U+00A0. Wenn der Scanner läuft. Dann entsteht in allen drei Fällen ein `IBAN`-Treffer mit `checksum_valid`.
3. (N) Gegeben ein Text mit Zero-Width-Joiner innerhalb eines gewöhnlichen Worts ohne Kennzeichen. Wenn der Scanner läuft. Dann entsteht kein Treffer; das Vorkommen wird nur als Zähler `zero_width_count` gemeldet, ohne Text.
4. (G) Gegeben ein Kennzeichen, das durch Zeichen unterbrochen ist, für die keine Regel eine eindeutige Zuordnung liefert (Annahme: mehr als ein Trennzeichen zwischen zwei Ziffern). Wenn der Scanner läuft. Dann wird der Kandidat als `heuristic` gemeldet und nicht verworfen.

### ST-RULE-03 Mappingfehler führt zur Sperre

Als Datenschutzverantwortliche möchte ich, dass eine Anfrage gesperrt wird, sobald ein Treffer nicht eindeutig auf das Original abgebildet werden kann, damit nie ein falsch ersetzter Text an einen Anbieter geht.

Quelle: §03 Detektion («bei Mappingfehler blockieren»); §03 Fail closed («Offsetfehler»); PRV-058; T02 · Abhängigkeiten: ST-RULE-01 · Grösse: S · Stufe: S2

1. (F) Gegeben ein Treffer, dessen zurückgerechneter Originalspan ausserhalb der Textlänge liegt oder `start >= end` ergibt. Wenn die Engine den Span validiert. Dann wird die Anfrage gesperrt und der Fake Provider erhält keinen Aufruf.
2. (F) Gegeben ein Treffer, bei dem die Normalisierung des Originalausschnitts nicht dem Ausschnitt der Analyseansicht entspricht. Wenn die Engine den Span validiert. Dann wird die Anfrage gesperrt.
3. (P) Gegeben ein Treffer mit konsistentem Mapping. Wenn die Engine den Span validiert. Dann wird der Kandidat unverändert an die Policy Engine übergeben.
4. (N) Gegeben eine Sperre nach Kriterium 1 oder 2. Wenn die Fehlerantwort und das Audit-Ereignis erzeugt werden. Dann enthalten beide weder Treffertext noch Offsets, nur Entscheid, Kategorienzählung und Grundcode.

### ST-RULE-04 AHV-Nummer (AHV13)

Als Datenschutzverantwortliche möchte ich, dass AHV-Nummern mit Präfix 756 und EAN-13-Prüfziffer erkannt werden, damit sie nach der Standardregel für `CH_ID` gesperrt werden können.

Quelle: P03; §03 Datenklassen (CH_ID); §03 Detektion (2. Punkt); PRV-059, FR-017; T01 · Abhängigkeiten: ST-RULE-01, ST-RULE-11 · Grösse: S · Stufe: S2

1. (P) Gegeben `AHV-Nr. 756.1234.5678.97`. Wenn der Scanner läuft. Dann entsteht ein Treffer `CH_AHV` mit `checksum_valid` über genau die 16 Zeichen.
2. (P) Gegeben dieselbe Nummer ohne Punkte (`7561234567897`). Wenn der Scanner läuft. Dann entsteht derselbe Treffertyp mit `checksum_valid`.
3. (N) Gegeben die 13-stellige Zahl `1234567890128` ohne Präfix 756 (EAN-13-Prüfziffer an sich gültig). Wenn der Scanner läuft. Dann entsteht kein `CH_AHV`-Treffer. Ein `CARD`-Kandidat nach ST-RULE-06 bleibt davon unberührt (Luhn ebenfalls gültig).
4. (G) Gegeben `756.1234.5678.90` (Prüfziffer falsch, richtig wäre 7). Wenn der Scanner läuft. Dann entsteht ein Treffer `CH_AHV` mit `validity = heuristic` gemäss ST-RULE-11 und keine Freigabe.
5. (G) Gegeben `756.1234.5678.97` unmittelbar gefolgt von einer weiteren Ziffer. Wenn der Scanner läuft. Dann entsteht kein `checksum_valid`-Treffer über einen Teilstring; die Ziffernfolge wird als Ganzes bewertet.

### ST-RULE-05 IBAN mit MOD-97

Als Datenschutzverantwortliche möchte ich, dass IBAN per Muster und MOD-97 erkannt werden, damit sie nach der Standardregel für `FINANCIAL` redigiert werden können.

Quelle: P03; §03 Datenklassen (FINANCIAL); §03 Detektion (2. Punkt); PRV-060, FR-018; T01 · Abhängigkeiten: ST-RULE-01, ST-RULE-11 · Grösse: M · Stufe: S2

1. (P) Gegeben `CH36 0000 0000 0000 0000 0`. Wenn der Scanner läuft. Dann entsteht ein Treffer `IBAN` mit `checksum_valid` über den ganzen Wert einschliesslich Leerzeichen.
2. (P) Gegeben `DE36 0000 0000 0000 0000 00` (22 Stellen). Wenn der Scanner läuft. Dann entsteht ein Treffer `IBAN` mit `checksum_valid`; die Länge wird je Ländercode geprüft.
3. (N) Gegeben `CH-Nr. 36` oder ein Wort mit zwei Buchstaben und zwei Ziffern ohne passende Länge. Wenn der Scanner läuft. Dann entsteht kein `IBAN`-Treffer.
4. (G) Gegeben `CH37 0000 0000 0000 0000 0` (Prüfziffer falsch). Wenn der Scanner läuft. Dann entsteht ein Treffer `IBAN` mit `validity = heuristic` und keine Freigabe.
5. (G) Gegeben eine IBAN in Kleinbuchstaben. Wenn der Scanner läuft. Dann wird sie wie die Grossschreibung behandelt.

Annahme: Die Ländertabelle (Ländercode, Länge) wird als versionierte Datei im Paket geführt. Der Umfang (nur CH/LI oder alle IBAN-Länder) ist offen, siehe O-3.

### ST-RULE-06 Kartennummer mit Luhn

Als Datenschutzverantwortliche möchte ich, dass Kartennummern per Muster und Luhn-Prüfung erkannt werden, damit sie nach der Standardregel für `FINANCIAL` redigiert werden können.

Quelle: §03 Datenklassen (FINANCIAL, «Karten»); §03 Detektion (2. Punkt); PRV-061 · Abhängigkeiten: ST-RULE-01, ST-RULE-11 · Grösse: S · Stufe: S2

1. (P) Gegeben `4242 4242 4242 4242` (öffentlich dokumentierte Testnummer). Wenn der Scanner läuft. Dann entsteht ein Treffer `CARD` mit `checksum_valid`.
2. (P) Gegeben `5555-5555-5555-4444` mit Bindestrichen. Wenn der Scanner läuft. Dann entsteht ein Treffer `CARD` mit `checksum_valid`.
3. (N) Gegeben eine zehnstellige Bestellnummer. Wenn der Scanner läuft. Dann entsteht kein `CARD`-Treffer (Annahme: zulässige Länge 13 bis 19 Ziffern).
4. (G) Gegeben `4242 4242 4242 4241` (Luhn falsch). Wenn der Scanner läuft. Dann entsteht ein Treffer `CARD` mit `validity = heuristic` und keine Freigabe.
5. (G) Gegeben die Ziffernfolge `7561234000028`, die zugleich als AHV-Nummer (EAN-13) und als Kartennummer (Luhn) gültig ist. Wenn der Scanner läuft. Dann werden beide Kandidaten mit `checksum_valid` gemeldet und nach ST-RULE-14 aufgelöst.

Hinweis: Die Testmatrix der Spezifikation nennt Karten nicht ausdrücklich in T01. Die Abnahme erfolgt über Unit-Tests und die Überlappungsfälle in T02.

### ST-RULE-07 E-Mail-Adresse

Als Fachmitarbeitende möchte ich, dass E-Mail-Adressen in meinem Text erkannt werden, damit sie vor dem Versand durch Platzhalter ersetzt werden.

Quelle: P03; §03 Datenklassen (CONTACT); §03 Transformation (Beispiel); FR-019; T01, T02 · Abhängigkeiten: ST-RULE-01, ST-RULE-02 · Grösse: S · Stufe: S2

1. (P) Gegeben `Kontakt: demo@example.test`. Wenn der Scanner läuft. Dann entsteht ein Treffer `EMAIL` bei `[9, 26)`.
2. (P) Gegeben `Demo.Person+rechnung@mail.example.org`. Wenn der Scanner läuft. Dann umfasst der Treffer die ganze Adresse einschliesslich Plus-Teil und Subdomain.
3. (N) Gegeben `Preis @ 12.50` oder ein Wort mit `@`, dessen Domainteil keinen Punkt enthält. Wenn der Scanner läuft. Dann entsteht kein `EMAIL`-Treffer.
4. (G) Gegeben `demo@example.test.` am Satzende. Wenn der Scanner läuft. Dann gehört der Schlusspunkt nicht zum Span.
5. (G) Gegeben `demo (at) example (punkt) test`. Wenn der Scanner läuft. Dann entsteht ein Treffer `EMAIL` mit `validity = heuristic` (Annahme: begrenzte Liste von Umschreibungen DE/EN/FR, siehe O-2).

### ST-RULE-08 Telefonnummer mit Länderkontext

Als Fachmitarbeitende möchte ich, dass Telefonnummern lokal und mit Länderkontext erkannt werden, damit sie vor dem Versand durch Platzhalter ersetzt werden.

Quelle: P03; §03 Datenklassen (CONTACT); §03 Detektion («Telefonnummern lokal mit Länderkontext»); PRV-063, FR-020; T01, T02 · Abhängigkeiten: ST-RULE-01 · Grösse: M · Stufe: S2

1. (P) Gegeben `+41 44 000 00 00`. Wenn der Scanner läuft. Dann entsteht ein Treffer `PHONE` über den ganzen Wert einschliesslich Pluszeichen.
2. (P) Gegeben `044 123 45 67` und Standardland CH. Wenn der Scanner läuft. Dann entsteht ein Treffer `PHONE`.
3. (P) Gegeben `0041 79 000 00 00` und `079/000 00 00`. Wenn der Scanner läuft. Dann entsteht je ein Treffer `PHONE`.
4. (N) Gegeben `Rechnung 2026-000123` oder ein Datum `14.12.2026`. Wenn der Scanner läuft. Dann entsteht kein `PHONE`-Treffer.
5. (G) Gegeben eine Ziffernfolge, die national gültig aussieht, aber keiner Nummernlänge des Standardlands entspricht. Wenn der Scanner läuft. Dann entsteht ein Treffer `PHONE` mit `validity = heuristic`, keine stille Freigabe.
6. (N) Gegeben ein beliebiger Scannerlauf. Wenn Telefonnummern geprüft werden. Dann erfolgt kein Netzwerkaufruf.

Annahme: Standardland CH, zusätzlich internationale Schreibweise mit `+` oder `00`. Bibliothek oder eigene Regeltabelle ist offen, siehe O-4.

### ST-RULE-09 Secret mit bekanntem Präfix

Als IT-Leitung möchte ich, dass Zugangsschlüssel mit bekannten Präfixen und private Schlüssel erkannt werden, damit eine Anfrage mit einem Secret nach der Standardregel gesperrt wird.

Quelle: P03; §03 Datenklassen (SECRET); §03 Detektion («Secret-Scanner mit bekannten Präfixen»); PRV-068, PRV-069, FR-023; T01 · Abhängigkeiten: ST-RULE-01 · Grösse: M · Stufe: S2

1. (P) Gegeben ein offensichtlich unechtes Test-Secret der Form `<bekanntes Präfix>…` mit vollständiger Mindestlänge (zur Laufzeit aus Teilstrings zusammengesetzt). Wenn der Scanner läuft. Dann entsteht ein Treffer `SECRET` über Präfix und Rumpf.
2. (P) Gegeben ein Textblock mit der Kopfzeile eines privaten Schlüssels im PEM-Format. Wenn der Scanner läuft. Dann entsteht ein Treffer `SECRET` vom Beginn der Kopfzeile bis zum Ende des Blocks oder des Texts.
3. (N) Gegeben ein bekanntes Präfix als einzelnes Wort ohne Rumpf, etwa in einem erklärenden Satz. Wenn der Scanner läuft. Dann entsteht kein `SECRET`-Treffer.
4. (G) Gegeben ein bekanntes Präfix mit einem Rumpf unter der Mindestlänge. Wenn der Scanner läuft. Dann entsteht ein Treffer `SECRET` mit `validity = heuristic`.
5. (N) Gegeben ein beliebiger Treffer. Wenn der Scanner ihn bewertet. Dann wird der Wert nie gegen einen externen Dienst geprüft und der Scanner öffnet keine Netzwerkverbindung.

Die Präfixliste ist eine versionierte Datendatei ohne Beispielschlüssel. Inhalt und Pflege sind offen, siehe O-5.

### ST-RULE-10 Secret über Entropieheuristik

Als IT-Leitung möchte ich, dass zufällig wirkende Zeichenketten ohne bekanntes Präfix als möglicher Schlüssel gemeldet werden, damit unbekannte Schlüsselformate nicht ungeprüft weitergehen.

Quelle: §03 Detektion («Entropieheuristik»); PRV-068; T01 · Abhängigkeiten: ST-RULE-09 · Grösse: M · Stufe: S2

1. (P) Gegeben eine zusammenhängende Zeichenkette aus gemischten Buchstaben und Ziffern oberhalb von Mindestlänge und Entropieschwelle, mit einem Schlüsselwort wie `password=` oder `token:` davor. Wenn der Scanner läuft. Dann entsteht ein Treffer `SECRET` mit `validity = heuristic` und einer Konfidenz oberhalb der Stufe ohne Schlüsselwort.
2. (N) Gegeben ein langes Wort der natürlichen Sprache (`Donaudampfschifffahrtsgesellschaft`). Wenn der Scanner läuft. Dann entsteht kein `SECRET`-Treffer.
3. (G) Gegeben eine 40-stellige Hexadezimalfolge ohne Schlüsselwort. Wenn der Scanner läuft. Dann entsteht ein Treffer `SECRET` mit `validity = heuristic`; die Policy entscheidet über die Aktion.
4. (N) Gegeben eine gültige IBAN oder AHV-Nummer. Wenn der Entropieteil läuft. Dann erzeugt er für diesen Span keinen zusätzlichen `SECRET`-Kandidaten.
5. (G) Gegeben zwei Läufe mit demselben Text. Wenn die Konfidenz berechnet wird. Dann ist sie identisch (keine Zufallskomponente).

Annahme: Mindestlänge und Schwelle sind Startwerte und werden am Kalibrierungssatz festgelegt (Master v0.2 §03 «Schwellen sind Startwerte»).

### ST-RULE-11 Heuristischer Treffer bei ungültiger Prüfziffer

Als Datenschutzverantwortliche möchte ich, dass Werte mit passendem Muster, aber falscher Prüfziffer als heuristischer Treffer mit eigener Konfidenz geführt werden, damit ein Tippfehler oder eine absichtliche Verfälschung nicht zur Freigabe führt.

Quelle: §03 Detektion (2. Punkt, «nicht automatisch freigeben; heuristischer Treffer mit eigener Konfidenz»); PRV-062; T02 · Abhängigkeiten: ST-RULE-01 · Grösse: S · Stufe: S2

1. (G) Gegeben je ein Wert mit falscher Prüfziffer für AHV, IBAN und Karte (ST-RULE-04 Kriterium 4, ST-RULE-05 Kriterium 4, ST-RULE-06 Kriterium 4). Wenn der Scanner läuft. Dann trägt jeder Kandidat den fachlichen Typ, `validity = heuristic` und eine je Regel konfigurierte Konfidenz, die sich von jener für `checksum_valid` unterscheidet.
2. (N) Gegeben ein heuristischer Kandidat. Wenn die Kandidatenliste an die Policy Engine geht. Dann ist der Kandidat enthalten; der Scanner filtert ihn nicht selbst aus.
3. (F) Gegeben ein heuristischer Kandidat, dessen Konfidenz unter der Schwelle der Policy-Regel liegt. Wenn die Policy entscheidet. Dann gilt `uncertain: block` der Policy (Annahme zur Auslegung, siehe O-1); eine Freigabe allein wegen falscher Prüfziffer ist ausgeschlossen.
4. (P) Gegeben ein Wert mit gültiger Prüfziffer. Wenn der Scanner läuft. Dann trägt der Kandidat `checksum_valid`; die Konfidenz wird nicht als Wahrscheinlichkeit einer sicheren Freigabe ausgewiesen.

### ST-RULE-12 Begrenzte Base64-Prüfung

Als Datenschutzverantwortliche möchte ich, dass Base64-Kandidaten einmal dekodiert und mit denselben Regeln geprüft werden, damit einfach kodierte Kennzeichen nicht unerkannt bleiben.

Quelle: §03 Detektion («Begrenzte Prüfung auf Verschleierung»); PRV-070; T02 · Abhängigkeiten: ST-RULE-04 bis ST-RULE-10 · Grösse: M · Stufe: S2

1. (P) Gegeben `Daten: ZGVtb0BleGFtcGxlLnRlc3Q=` (kodiert `demo@example.test`). Wenn der Scanner läuft. Dann entsteht ein Treffer `EMAIL`, dessen Originalspan den gesamten Base64-Abschnitt umfasst.
2. (N) Gegeben ein gewöhnliches Wort, das zufällig nur Base64-Zeichen enthält (`Zusammenfassung`). Wenn der Scanner läuft. Dann wird es nicht als Kandidat behandelt (Annahme: Mindestlänge und gültige Auffüllung erforderlich).
3. (G) Gegeben ein Base64-Abschnitt, der sauber zu Text ohne Regeltreffer und ohne weiteren kodierten Kandidaten dekodiert. Wenn der Scanner läuft. Dann entsteht kein Treffer aus dem dekodierten Inhalt; der Abschnitt läuft weiter durch die Entropieprüfung nach ST-RULE-10.
4. (F) Gegeben ein Base64-Abschnitt, der zu Binärdaten oder nicht gültigem UTF-8 dekodiert. Wenn der Scanner läuft. Dann greift ST-RULE-13.
5. (N) Gegeben ein dekodierter Inhalt. Wenn der Scannerlauf endet. Dann existiert er nur im Arbeitsspeicher des Requests und erscheint in keinem Log, Trace oder Audit-Feld.

### ST-RULE-13 Nicht analysierbare kodierte Inhalte sperren

Als Datenschutzverantwortliche möchte ich, dass kodierte Inhalte, die nicht sicher geprüft werden können, zur Sperre führen, damit Verschleierung kein Weg an der Prüfung vorbei ist.

Quelle: §03 Detektion («bei nicht sicher analysierbaren kodierten Inhalten sperren. Keine beliebig rekursive Dekompression»); §03 Fail closed («nicht unterstützte Eingabe»); PRV-070, PRV-071; T02 · Abhängigkeiten: ST-RULE-12 · Grösse: S · Stufe: S2

1. (F) Gegeben `WkdWdGIwQmxlR0Z0Y0d4bExuUmxjM1E9` (dieselbe Adresse zweifach kodiert) und eine Maximaltiefe von 1. Wenn der Scanner läuft. Dann erkennt er im Ergebnis der ersten Stufe erneut einen Base64-Kandidaten, dekodiert nicht weiter und sperrt die Anfrage.
2. (F) Gegeben ein Base64-Abschnitt oberhalb der Mindestlänge, der zu Binärdaten dekodiert. Wenn der Scanner läuft. Dann meldet der Scanner `unanalyzable_encoded_content` und die Anfrage wird gesperrt.
3. (F) Gegeben ein zusammenhängender kodierter Block, der das Grössenlimit für Dekodierung überschreitet. Wenn der Scanner läuft. Dann wird nicht abgeschnitten, sondern gesperrt; die Laufzeit bleibt unter dem Zeitlimit des Scanners.
4. (N) Gegeben ein Text ohne kodierte Abschnitte. Wenn der Scanner läuft. Dann wird `unanalyzable_encoded_content` nicht gesetzt.

Annahme: Maximaltiefe 1, Mindestlänge und Grössenlimit als Konfigurationswerte der Plattform, nicht je Mandant absenkbar. Werte offen, siehe O-6.

### ST-RULE-14 Deterministische Überlappungsauflösung

Als Entwickler möchte ich, dass überlappende Kandidaten nach einer festen Regel aufgelöst werden, damit derselbe Text mit derselben Policy-Version immer dieselbe Transformation ergibt.

Quelle: §02 Lifecycle 4; §03 Detektion (letzter Punkt); §03 Policy-Format (Aktionsrang); PRV-072; T02, T17 · Abhängigkeiten: ST-RULE-04 bis ST-RULE-10, POL-01 (Aktion je Typ) · Grösse: M · Stufe: S2

Regel in dieser Reihenfolge:

| Rang | Kriterium | Herkunft |
|---|---|---|
| 1 | stärkste Aktion: BLOCK > REDACT > PSEUDONYMIZE > ALLOW | Master v0.2 §03 |
| 2 | längster Span (Codepoints im Original) | Master v0.2 §03 |
| 3 | kleinster `start` | Annahme |
| 4 | feste Typrangfolge aus einer versionierten Liste | Annahme |
| 5 | `rule_id` in lexikografischer Reihenfolge | Annahme |

1. (P) Gegeben `7561234000028` mit den Kandidaten `CH_AHV` (BLOCK) und `CARD` (REDACT), beide `checksum_valid`, auf demselben Span. Wenn aufgelöst wird. Dann gewinnt `CH_AHV`.
2. (P) Gegeben zwei Kandidaten mit gleicher Aktion, von denen einer den anderen vollständig enthält. Wenn aufgelöst wird. Dann gewinnt der längere Span.
3. (G) Gegeben zwei Kandidaten mit gleicher Aktion, gleicher Länge und teilweiser Überlappung. Wenn hundertmal mit vertauschter Eingabereihenfolge aufgelöst wird. Dann ist das Ergebnis jedes Mal identisch.
4. (N) Gegeben zwei Kandidaten ohne gemeinsamen Codepoint. Wenn aufgelöst wird. Dann bleiben beide erhalten.
5. (F) Gegeben ein Regelkandidat und ein überlappender Kandidat des Klassifikators mit schwächerer Aktion. Wenn aufgelöst wird. Dann bleibt der Regelkandidat bestehen; der Klassifikator kann ihn nicht aufheben oder verkürzen.
6. (F) Gegeben ein unterlegener Kandidat, der über den Gewinner hinausragt. Wenn aufgelöst wird. Dann bleibt der überstehende Teil geschützt (Annahme: Vereinigung der Spans unter der stärkeren Aktion); kein Zeichen eines Kandidaten wird durch die Auflösung ungeschützt.

### ST-RULE-15 Scanner läuft immer, lokal und fail-closed

Als IT-Leitung möchte ich, dass der Rule Scanner bei jeder Anfrage unabhängig vom Klassifikator läuft und bei eigenem Fehler sperrt, damit ein Ausfall nie zu einer ungeprüften Weitergabe führt.

Quelle: Leitplanken (Deny by default); §03 Verarbeitungsstrategie 1 und 3; §03 Fail closed; PRV-034, PRV-069; T03, T16 · Abhängigkeiten: ST-RULE-01 · Grösse: S · Stufe: S2

1. (P) Gegeben eine Anfrage mit mehreren Nachrichten im Verlauf. Wenn die Prüfung läuft. Dann wird jedes texttragende Feld gescannt, auch Nachrichten der Rolle `assistant`.
2. (F) Gegeben eine Ausnahme oder Zeitüberschreitung in einer Regel. Wenn der Scanner läuft. Dann wird die Anfrage gesperrt; es gibt kein Teilergebnis und keinen Provideraufruf.
3. (F) Gegeben ein nicht verfügbarer Klassifikator. Wenn die Anfrage eintrifft. Dann wird gesperrt; ein Scannerergebnis ohne Treffer gilt nicht als Freigabe.
4. (N) Gegeben ein Text mit Canary-Wert und Treffer. Wenn Logs, Metriken und Audit geprüft werden. Dann enthalten sie nur Typ und Anzahl, keinen Treffertext und keinen Hash davon.
5. (G) Gegeben ein Text an der Grössengrenze von 64 KiB mit vielen Beinahe-Treffern. Wenn der Scanner läuft. Dann bleibt die Laufzeit unter dem konfigurierten Zeitlimit (Annahme: Muster ohne übermässiges Backtracking, Nachweis per Test).

### ST-RULE-16 Testvektoren und Recall-Nachweis Regelteil

Als Datenschutzverantwortliche möchte ich einen versionierten Satz synthetischer Testvektoren mit Messergebnis für den Regelteil, damit die Grenzen der Erkennung belegt und dokumentiert sind.

Quelle: §10 Testdaten; §10 T01, T02; §10 Erkennungsbenchmark; FR-024; PRIV-01, QA-01 · Abhängigkeiten: ST-RULE-01 bis ST-RULE-15; für den Nachweis am Fake Provider PRIV-02 · Grösse: M · Stufe: S2, Nachweis am Fake Provider S3

1. (P) Gegeben der Holdout-Satz mit mindestens 100 Treffern je kritischer strukturierter Kategorie. Wenn die Regel-Baseline läuft. Dann wird der Recall für standardformatierte AHV, IBAN und Secrets je Kategorie ausgewiesen und mit dem Startziel 99 % verglichen.
2. (F) Gegeben ein Recall unter dem Startziel. Wenn das Ergebnis bewertet wird. Dann wird die Kategorie oder Route eingeschränkt; Schwellen werden nicht zum Bestehen gelockert.
3. (N) Gegeben der Vektorsatz. Wenn die CI ihn prüft. Dann enthält er nur reservierte Testdomains, nachgerechnete Prüfziffern und Secrets ausschliesslich als `text_parts`; ein Verstoss lässt den Lauf scheitern.
4. (P) Gegeben T01 und T02 mit dem Regelteil. Wenn sie gegen den Fake Provider laufen. Dann erreicht kein Originalwert eines Regeltreffers den Fake Provider.
5. (G) Gegeben der Messbericht. Wenn er veröffentlicht wird. Dann nennt er Fehlerbeispiele als Kategorien ohne Rohwerte und macht keine Aussage über Vollständigkeit ausserhalb des Holdout-Satzes.

## 5. Rückverfolgbarkeit

| Story | Quelle (Master v0.2) | Anforderung | Test |
|---|---|---|---|
| ST-RULE-01 | P03; §02 Lifecycle 2; §03 Detektion | PRV-055 | T02 |
| ST-RULE-02 | P03; §03 Detektion | PRV-056, PRV-057 | T02 |
| ST-RULE-03 | §03 Detektion; §03 Fail closed | PRV-058 | T02 |
| ST-RULE-04 | P03; §03 Datenklassen; §03 Detektion | PRV-059, FR-017 | T01 |
| ST-RULE-05 | P03; §03 Datenklassen; §03 Detektion | PRV-060, FR-018 | T01 |
| ST-RULE-06 | §03 Datenklassen; §03 Detektion | PRV-061 | T02 (Überlappung), Unit |
| ST-RULE-07 | P03; §03 Datenklassen; §03 Transformation | FR-019 | T01, T02 |
| ST-RULE-08 | P03; §03 Detektion | PRV-063, FR-020 | T01, T02 |
| ST-RULE-09 | P03; §03 Datenklassen; §03 Detektion | PRV-068, PRV-069, FR-023 | T01 |
| ST-RULE-10 | §03 Detektion | PRV-068 | T01 |
| ST-RULE-11 | §03 Detektion | PRV-062 | T02 |
| ST-RULE-12 | §03 Detektion | PRV-070 | T02 |
| ST-RULE-13 | §03 Detektion; §03 Fail closed | PRV-070, PRV-071 | T02 |
| ST-RULE-14 | §02 Lifecycle 4; §03 Detektion; §03 Policy-Format | PRV-072 | T02, T17 |
| ST-RULE-15 | Leitplanken; §03 Verarbeitungsstrategie; §03 Fail closed | PRV-034, PRV-069 | T03, T16 |
| ST-RULE-16 | §10 Testdaten; §10 Erkennungsbenchmark | FR-024 | T01, T02 |

Alle Stories gehören zum Spec-Ticket PRIV-01 (Regelteil) und zur Roadmap-Stufe S2 («CH-Regeln», Gate «deterministische Securityfixtures grün»).

## 6. Nachrechnung der Beispielwerte

Ausgeführt mit `python3 -I` (nur Standardbibliothek, Einmalskript, nicht im Repo abgelegt) am 15.12.2026; alle Werte im Lauf bestätigt:

| Wert | Verfahren | Ergebnis |
|---|---|---|
| `756.1234.5678.97` | EAN-13 über `756123456789` | Prüfziffer 7, gültig |
| `756.1234.5678.90` | EAN-13 | ungültig (erwartet 7) |
| `CH36 0000 0000 0000 0000 0` | MOD-97, 21 Stellen | Rest 1, gültig |
| `DE36 0000 0000 0000 0000 00` | MOD-97, 22 Stellen | Rest 1, gültig |
| `CH37 0000 0000 0000 0000 0` | MOD-97 | ungültig |
| `4242 4242 4242 4242`, `5555-5555-5555-4444` | Luhn | gültig |
| `4242 4242 4242 4241` | Luhn | ungültig |
| `7561234000028` | EAN-13 und Luhn | beide gültig (Überlappungsfall) |
| `1234567890128` | EAN-13 und Luhn | beide gültig, kein Präfix 756 |
| `WkdWdGIwQmxlR0Z0Y0d4bExuUmxjM1E9` | Base64 zweifach | Stufe 1 ergibt `ZGVtb0BleGFtcGxlLnRlc3Q=`, Stufe 2 die Adresse |
| `Zusammenfassung` | Länge mod 4 | 3, ohne Auffüllung kein gültiges Base64 |
| `ﬁx: 756.1234.5678.97` | `unicodedata.normalize("NFKC")` | Länge 20 → 21; AHV-Start 4 → 5 |
| `ZGVtb0BleGFtcGxlLnRlc3Q=` | Base64-Dekodierung | `demo@example.test` |
| `Kontakt: demo@example.test` | Index | Adresse bei `[9, 26)` |

## 7. Änderungsvorschläge

| Nr. | Änderungsvorschlag | Begründung |
|---|---|---|
| Ä-1 | T01 um «Karte» und «Telefon» ergänzen. | §03 verlangt beide Regeln, die Testmatrix nennt sie nicht ausdrücklich. |
| Ä-2 | Policy-Format um die Typen `CARD` und `PHONE` sowie um eine Angabe zur Behandlung von `validity = heuristic` ergänzen. | Das illustrative Format nennt nur `CH_AHV`, `EMAIL`, `IBAN`, `SECRET`, `PERSON`, `HIGH_RISK`; die Aktion für heuristische Treffer ist nicht festgelegt (PRV-062). |
| Ä-3 | Tie-Breaker der Überlappungsregel gemäss Tabelle in ST-RULE-14 (Rang 3 bis 5) in die Spezifikation oder ADR-003 aufnehmen. | §03 verlangt einen «stabilen Tie-Breaker», definiert ihn aber nicht (PRV-072). |

## 8. Auswirkungen auf das Backlog

1. PRIV-01 wird in einen Regelteil (dieses Epic, 16 Stories) und einen Klassifikatorteil geteilt; der Regelteil ist ohne Inferenzdienst lieferbar und testbar.
2. ST-RULE-01, ST-RULE-03 und ST-RULE-11 sind Voraussetzung für alle Typ-Stories und kommen zuerst.
3. ST-RULE-14 braucht die Zuordnung Typ → Aktion aus POL-01; bis dahin wird mit der Standardtabelle aus §03 «Datenklassen» getestet.
4. ST-RULE-16 liefert die Regel-Baseline für den Modellvergleich (Master v0.2 §03 «Modellvergleich vor Pilot»).
5. Demo D1 (Team-Charter §13) verlangt zusätzlich IP-Adressen, Vertraulichkeitsmarker und eigene Begriffe der Richtlinie. Diese Typen gehören nicht zum Auftrag dieses Pakets und brauchen eigene Stories (siehe O-7).

## Offene Punkte

| Nr. | Offener Punkt | Optionen | Empfehlung |
|---|---|---|---|
| O-1 | Aktion für heuristische Treffer unterhalb der Regelschwelle | a) `uncertain: block`; b) Aktion des Typs unabhängig von der Konfidenz; c) eigene Policy-Einstellung | b) für BLOCK- und REDACT-Typen, sonst a); Entscheid in POL-01 |
| O-2 | Umfang «alternative Schreibweisen» (Umschreibungen wie «(at)», Trennzeichenvarianten) | feste kleine Liste; mandantenspezifisch erweiterbar | feste Liste im MVP, Erweiterung nach Messung |
| O-3 | IBAN-Länderumfang | nur CH/LI; alle Länder des IBAN-Registers | alle Länder mit Längentabelle; Herkunft und Stand der Tabelle dokumentieren |
| O-4 | Telefonerkennung: eigene Regeltabelle oder Bibliothek | eigene Regeln für CH und internationale Form; Fremdbibliothek nach Lizenz- und Grössenprüfung | Entscheid per ADR nach Lizenzprüfung; bis dahin eigene Regeln für CH |
| O-5 | Inhalt und Pflege der Präfixliste für Secrets | eigene Liste; Ableitung aus einer geprüften offenen Regelsammlung | Start mit kleiner eigener Liste, Erweiterung nach Lizenzprüfung; Liste ohne Beispielschlüssel |
| O-6 | Grenzwerte der Verschleierungsprüfung (Maximaltiefe, Mindestlänge, Grössenlimit) und Fehlercode bei Sperre wegen Mapping- oder Kodierungsfehler (403 `POLICY_BLOCKED` oder 503 `PRIVACY_UNAVAILABLE`) | Werte nach Messung; Code gemäss Fehlervertrag §06 | Tiefe 1; übrige Werte nach Messung im Spike; Code im API-Vertrag festlegen |
| O-7 | Regeln für die D1-Zusatztypen IP-Adresse, Vertraulichkeitsmarker, eigene Begriffe | a) Stories ST-RULE-17 ff. in diesem Epic; b) eigenes Epic «Mandantenregeln» | a) für IP-Adressen als Änderungsvorschlag (Master v0.2 nennt sie nicht); b) für Marker und eigene Begriffe (Master v0.2 §03 CONFIDENTIAL, «mandantenspezifische Regeln») |
