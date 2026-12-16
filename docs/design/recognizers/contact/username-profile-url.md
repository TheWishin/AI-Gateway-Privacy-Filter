# Erkennungstyp CONTACT: Benutzernamen und Profil-URLs

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 Detektion, §03 Datenklassen (CONTACT, Default PSEUDONYMIZE), §03 Transformation, §02 Request Lifecycle Schritt 2 (keine URL-Auflösung); Team-Charter §10, §11

Rolle: Entwickler für regelbasierte Erkennung

## 1. Zweck und Dateien

| Datei | Inhalt |
|---|---|
| `docs/design/recognizers/contact/username-profile-url.md` | dieses Dokument |
| `tests/fixtures/recognizers/contact/username-profile-url.jsonl` | 66 synthetische Testvektoren (33 mit Treffer, 33 ohne) |
| `spikes/recognizers/contact/username-profile-url/reference.py` | Referenzprüfer, nur Python-Standardbibliothek |

**Annahme:** Benutzernamen und Profil-URLs gehören zur Datenklasse CONTACT. Die Master-Spezifikation nennt für CONTACT nur E-Mail, Telefon und Adresse als Beispiele. Die Einordnung ist deshalb eine Annahme und als Offener Punkt O1 zur Bestätigung vorgelegt.

## 2. Definition

| Typ (`expect.type`) | Definition | Spanne |
|---|---|---|
| `USERNAME` | Kennung eines Kontos auf einer Plattform, die im Text als Konto einer Person erscheint: `@`-Handle in Prosa, Wert nach einem Kontextwort (Abschnitt 6) oder Fediverse-Adresse `@name@host` | nur der Name, **ohne** führendes `@`, ohne Anführungszeichen |
| `PROFILE_URL` | URL, deren Host und Pfad nach der Konfigurationstabelle (Abschnitt 4) ein Profil oder ein Objekt unter einem Benutzerkonto bezeichnen | **ganze URL** ab Schema (oder ab Host ohne Schema) bis Tokenende, ohne nachgestellte Satzzeichen |

Nicht erfasst: E-Mail-Adressen (Paket `email`), Code-Erwähnungen (Decorators, Annotationen, Paket-Scopes `@scope/paket`, CSS-At-Regeln, Doku-Tags), Gruppen-Erwähnungen (`@channel`, `@here`, `@everyone`), Systemkonten (`root`, `admin` usw.), URLs ohne Profilpfad, Zugangsdaten in URLs (`user:pass@host`, Paket Secrets).

**Grundsatz:** Jede URL wird ausschliesslich als Zeichenkette geprüft. Der Erkenner ruft keine URL ab, löst keinen Hostnamen auf, folgt keiner Weiterleitung und prüft nicht, ob ein Konto existiert (§02 Schritt 2). Auch der Referenzprüfer öffnet keine Netzwerkverbindung.

### 2.1 Begründung der Spannen

| Entscheid | Gewählt | Alternative | Begründung |
|---|---|---|---|
| Handle ohne `@` | `@[USERNAME_1]` bleibt lesbar | `@` in der Spanne | Gleiche Entität aus «@demo_x» und «Benutzername: demo_x» erhält denselben Platzhalter; die Erwähnungsform bleibt für das externe Modell verständlich (analog Anrede ausserhalb bei PERSON). |
| Ganze URL | `[PROFILE_URL_1]` | nur Handle im Pfad ersetzen | Weitere Pfad- und Query-Teile (Repo-Namen, Beitrags-IDs, `?id=`) können das Konto ebenfalls identifizieren. Teilersetzung hinterlässt solche Reste. Der Verlust (Plattformname) ist für die meisten Anfragen unerheblich. Option «Host behalten» siehe O2. |
| Fediverse ganz | `name@host` als ein `USERNAME` | Name und Host getrennt | Erst Name und Instanz zusammen bezeichnen das Konto. |

## 3. Formate und Schreibvarianten

| Nr. | Form | Beispiel (fiktiv) | Typ |
|---|---|---|---|
| F1 | `@`-Handle in Prosa | «Danke @demo_person_test für …» | USERNAME |
| F2 | Handle mit Punkten oder Bindestrich | «@demo.person.test», «@demo-user-000» | USERNAME |
| F3 | Fediverse-Adresse | «@demo_person@social.example» | USERNAME |
| F4 | Kontextwort + Trennzeichen + Wert | «Benutzername: demo.person.test», «Login: «demo.login.test»» | USERNAME |
| F5 | Kontextwort + Trennwort | «Mon nom d'utilisateur est demo_utilisateur_test» | USERNAME |
| F6 | Profil-URL mit Schema | «https://www.linkedin.com/in/demo-person-test-000/» | PROFILE_URL |
| F7 | Profil-URL ohne Schema, konfigurierter Host | «github.com/demo-person-test» | PROFILE_URL |
| F8 | Generisches `/@name` auf beliebigem Host, nur mit Schema | «https://social.example/@demo_person_test» | PROFILE_URL |
| F9 | Verschleierung: Vollbreite, Zero-Width, Grossschreibung | «＠ｄｅｍｏ＿ｔｅｓｔ», «git​hub.com/…» | wie Grundform |

Alle Handles in diesem Dokument und in den Vektoren sind erfunden und enthalten eine der Markierungen `demo`, `test`, `beispiel` oder `fiktiv`; der Referenzprüfer erzwingt das für jede erwartete Spanne. Ob ein gleichlautendes Konto auf einer realen Plattform existiert, wurde bewusst nicht geprüft (keine Abfragen).

## 4. Konfigurationstabelle Profil-URLs

Plattformformate: **UNVERIFIZIERT (Modellwissen)**, nicht gegen Plattformdokumentation geprüft. Die Tabelle ist Konfiguration, nicht Code; Mandanten sollen eigene Zeilen ergänzen können (O3).

| Nr. | Host-Muster | Pfadmuster | Position des Namens | Reservierte erste Segmente (Auszug) |
|---|---|---|---|---|
| U1 | `linkedin.com` | `/in/{name}` | Segment 2 | – |
| U2 | `xing.com` | `/profile/{name}` | Segment 2 | – |
| U3 | `github.com` | `/{name}[/…]` | Segment 1 | features, pricing, topics, orgs, marketplace, settings, login … |
| U4 | `gitlab.com` | `/{name}[/…]` | Segment 1 | users, explore, dashboard, projects, groups, help … |
| U5 | `x.com`, `twitter.com` | `/{name}[/…]` | Segment 1 | home, i, explore, search, intent, hashtag, settings … |
| U6 | `instagram.com` | `/{name}[/…]` | Segment 1 | p, reel, reels, explore, accounts, stories … |
| U7 | `facebook.com` | `/{name}[/…]` | Segment 1 | pages, groups, events, watch, profile.php, people … |
| U8 | `tiktok.com`, `youtube.com` | `/@{name}` | Segment 1 ohne `@` | – |
| U9 | `youtube.com` | `/c/{name}`, `/user/{name}` | Segment 2 | – |
| U10 | `reddit.com` | `/u/{name}`, `/user/{name}` | Segment 2 | – |
| U11 | `stackoverflow.com` | `/users/{digits}/{name}` | Segment 3 | – |
| U12 | `npmjs.com` | `/~{name}` | Segment 1 ohne `~` | – |
| U13 | `social.example` (fiktiv) | `/u/{name}` | Segment 2 | – |
| U14 | `profil.test` (fiktiv) | `/{name}` | Segment 1 | hilfe, suche, login … |
| G1 | jeder Host mit Punkt, **nur mit** `http(s)://` | `/@{name}[/…]` | Segment 1 ohne `@` | – |

Regeln zur Tabelle:

1. Host-Vergleich ohne Gross-/Kleinschreibung, Port und abschliessender Punkt werden entfernt.
2. Zugelassene Subdomains: `www`, `m`, `mobile`, `old` und jede zweibuchstabige Länderkennung (`ch.linkedin.com`). Andere Subdomains (`docs.github.com`) treffen nicht.
3. Ohne Schema trifft nur ein konfigurierter Host (U1 bis U14), G1 nie.
4. Das Namenssegment `{name}`: 1 bis 100 Codepoints, Buchstaben/Ziffern (Unicode), `.`, `_`, `-`, `%`; mindestens ein Buchstabe oder eine Ziffer. Reservierte Werte werden ohne Gross-/Kleinschreibung verglichen.
5. Enthält die Authority ein `@` (Userinfo), wird keine Spanne erzeugt (Secrets-Paket, O5).
6. Trifft ein konfigurierter Host kein Pfadmuster, wird G1 trotzdem geprüft (Beispiel `social.example/@name`).

## 5. Erkennungsverfahren

Drei Regeln laufen auf derselben Analyseansicht. Alle Schleifen haben feste Obergrenzen; die Gesamtarbeit wächst linear mit der Eingabelänge. Es gibt keine verschachtelten Quantoren und keine Rückverfolgung über unbeschränkte Längen.

### 5.1 R1 Profil-URL

1. Text an Leerraum und an `<>"'`«»‹›` in Token teilen.
2. Im Token `http://` oder `https://` suchen; sonst Tokenanfang nach öffnenden Klammern `([{` als schemalose Kandidatin.
3. Nachgestellte `.,;:!?` entfernen; `)]}` nur entfernen, wenn im Kandidaten unbalanciert (Markdown-Link, Klammer im Satz).
4. Authority bis zum ersten `/`, `?` oder `#` abtrennen; Pfad ohne Query und Fragment in Segmente teilen.
5. Host und Pfad gegen Abschnitt 4 prüfen; Treffer ergibt die Spanne aus Schritt 3.

### 5.2 R2 `@`-Handle (ohne Kontextwort)

Ein `@`-Handle in Prosa wird **auch ohne Kontextwort** erkannt, weil das führende `@` in Fliesstext ein starkes Signal ist. Dafür gelten diese Ausschlüsse:

| Nr. | Bedingung | Ergebnis |
|---|---|---|
| H1 | Zeichen vor `@` ist nicht Textanfang, Leerraum oder `( [ { « ‹ " ' “ „ ‘ , ; : ! ? – —` | kein Treffer (E-Mail, Pfad, `icon@2x`) |
| H2 | Name aus `[A-Za-z0-9_.-]`, 2 bis 39 Zeichen nach Entfernen von `.`/`-` am Ende; erstes Zeichen nicht `.`/`-`; kein `..`; mindestens ein Buchstabe | sonst kein Treffer (`@ 18 Uhr`, `@18:00`, `@a`) |
| H3 | Lauf länger als 39 Zeichen | verworfen, nie abgeschnitten |
| H4 | Name geht mit einem Nicht-ASCII-Buchstaben weiter | verworfen (bekannte Grenze, Abschnitt 10) |
| H5 | direkt folgt `/` oder `(` | kein Treffer (Paket-Scope, Aufruf, Decorator mit Argumenten) |
| H6 | direkt folgt `@` + Domain mit mindestens zwei Labels und alphabetischer TLD | Fediverse: Spanne `name@domain` |
| H7 | Name (klein) in Stoppliste Code/Gruppen (`property`, `dataclass`, `override`, `param`, `returns`, `media`, `import`, `keyframes`, `channel`, `here`, `everyone`, `all` …) | kein Treffer |
| H8 | Name (klein) in Systemnamen (`root`, `admin`, `administrator`, `system`, `guest`, `support`, `noreply`, `postmaster` …) | kein Treffer |
| H9 | `@` liegt in Markdown-Code (Codeblock mit ``` oder Inline-Code) | kein Treffer |
| H10 | `@name` steht allein (ggf. mit Argumenten) auf der Zeile und die nächste nicht leere Zeile beginnt mit `def`, `class`, `async`, `function`, `public`, `private`, `protected`, `static`, `export`, `fun` oder `@` | Decorator, kein Treffer |
| H11 | `@` liegt innerhalb einer R1-Spanne | kein eigener Treffer |

### 5.3 R3 Kontextwort + Wert

1. Kontextwort (Abschnitt 6) mit Wortgrenzen, ohne Gross-/Kleinschreibung.
2. Danach höchstens 3 Leerzeichen, dann `:` oder `=` oder ein Trennwort (`ist`, `lautet`, `est`, `è`, `is`), dann höchstens 3 Leerzeichen.
3. Optional ein öffnendes Anführungszeichen und ein `@`.
4. Wert: Buchstaben/Ziffern (Unicode), `.`, `_`, `-`; 2 bis 64 Zeichen; beginnt mit Buchstabe oder Ziffer; enthält einen Buchstaben; kein `..`.
5. Folgt direkt `@`, ist es eine E-Mail-Adresse: kein Treffer. Systemnamen (H8) ergeben keinen Treffer.

### 5.4 Konfidenz und Überlappung

| Regel | Konfidenz (Startwert) |
|---|---|
| R1 konfigurierter Host | 0.90 |
| R3 Kontext | 0.85 |
| R1 generisch G1 | 0.75 |
| R2 Handle | 0.70 |

Startwerte ohne Messung; Festlegung erst mit dem Erkennungsbenchmark (§03 «Schwellen sind Startwerte»). Überlappungen innerhalb dieses Erkenners: längste Spanne zuerst, dann früherer Start, dann Regelname. Überlappung mit anderen Erkennern regelt §03 (stärkste Aktion, längster Span, stabiler Tie-Breaker).

### 5.5 Längenobergrenzen

| Grösse | Grenze |
|---|---|
| Eingabe pro Aufruf | 65 536 Codepoints (Bodylimit 64 KiB, §02); darüber Fehler, der Aufrufer sperrt |
| URL-Token | 2 048 Codepoints; längere Token werden von R1 nicht bewertet (O4) |
| Host / Fediverse-Domain | 253 |
| Namenssegment in URL | 100 |
| Handle (R2) | 2 bis 39 |
| Kontextwert (R3) | 2 bis 64 |
| Leerraum um Trennzeichen | je 3 |

## 6. Kontextwörter

| Sprache | Stark | Schwach (nur mit `:`/`=`/Trennwort) |
|---|---|---|
| DE | Benutzername, Benutzer-Name, Nutzername, Benutzerkennung, Anmeldename | Benutzer, Login, Handle |
| FR | nom d'utilisateur (auch mit ’), identifiant, pseudo | utilisateur, login |
| IT | nome utente, nickname | utente, login |
| EN | username, user name, screen name | user, login, handle |

Alle Kontextwörter verlangen in R3 ein Trennzeichen oder Trennwort. «Konto»/«compte»/«account» sind bewusst ausgeschlossen, weil sie in Treuhandtexten meist Bank- oder Buchhaltungskonten bezeichnen (Kollision mit FINANCIAL).

## 7. Normalisierung

1. Analyseansicht: jedes Zeichen einzeln NFKC-normalisiert, Formatzeichen (Unicode-Kategorie Cf, u. a. Zero-Width) entfernt. Jedes Zeichen der Ansicht kennt seinen Originalindex.
2. Spannen werden auf das Original zurückgerechnet: Start = Originalindex des ersten, Ende = Originalindex des letzten Zeichens + 1. Entfernte Zeichen innerhalb der Spanne gehören dazu (Vektoren e02, e04).
3. Schlüssel für gleiche Entität im Request (Platzhalterzuordnung): USERNAME klein geschrieben, ohne `@`; PROFILE_URL mit kleinem Host, ohne Schema, ohne `www.`, ohne abschliessenden `/`, ohne Query und Fragment. **Annahme:** Plattformen behandeln Handles ohne Gross-/Kleinschreibung (UNVERIFIZIERT, Modellwissen).
4. Handle und URL mit demselben Namen erhalten verschiedene Platzhalter (O2).

## 8. Fehlalarm-Risiken

| Risiko | Beispiel | Massnahme |
|---|---|---|
| Decorators, Annotationen ausserhalb von Codeblöcken | `@property`, `@app.route(…)` | H5, H7, H10 |
| Paket-Scopes | `@types/node`, `@demo-scope/paket-test` | H5 |
| CSS, Doku-Tags | `@media`, `@param` | H7 |
| Gruppen-Erwähnungen | `@channel` | H7 |
| Firmen- und Projektkonten | «@demo.firma.test», `github.com/<org>/repo` | nicht unterscheidbar; Pseudonymisierung ist unkritisch, als Fehlalarm akzeptiert |
| Gewöhnliche URL auf Plattform-Host | `github.com/features/actions`, `x.com/home` | reservierte Segmente (Liste muss gepflegt werden) |
| `@` als «bei»/«à» | «Treffen @ 18 Uhr», «@18:00» | H1, H2 |
| Kontextwort in anderer Bedeutung | «Login: 08:00 Uhr», «Login-Seite: …» | Wert braucht Buchstaben; Trennzeichen direkt nach Kontextwort |

## 9. Standard-Policy-Aktion

| Typ | Datenklasse | Aktion (Master v0.2 §03) | Platzhalter |
|---|---|---|---|
| USERNAME | CONTACT (Annahme) | PSEUDONYMIZE | `[USERNAME_n]` |
| PROFILE_URL | CONTACT (Annahme) | PSEUDONYMIZE | `[PROFILE_URL_n]` |

Keine Abweichung von §03 vorgeschlagen. Die Entitätsnamen `USERNAME` und `PROFILE_URL` für das Policy-Format sind eine Annahme (das illustrative Policy-Format in §03 nennt sie nicht). Pseudonymisierte Texte können weiterhin personenbezogen sein.

## 10. Bekannte Grenzen

1. Die Erkennung ist nicht lückenlos. Handles ohne `@` und ohne Kontextwort («schreib demo_x an») erkennt dieser Erkenner nicht; das bleibt Aufgabe des lokalen Klassifikators.
2. Nicht-ASCII-Handles (H4, Vektor g03) werden verworfen statt erkannt.
3. Nur konfigurierte Plattformen (plus G1); neue Plattformen und Kurz-URLs (Weiterleitungsdienste) werden nicht erkannt, weil nichts aufgelöst wird.
4. Benutzernamen in Query-Parametern (`?user=…`), in URL-Userinfo und in kodierter Form (Base64, Prozentkodierung des ganzen Pfads) sind nicht abgedeckt.
5. Code ohne Markdown-Markierung wird nur über Stoppliste und Deklarationszeile erkannt; ein Decorator mit unbekanntem Namen vor nicht gelisteter Deklaration kann als Handle gelten.
6. Wörtliche Umschreibungen («at demo_x», «demo_x auf Instagram») werden nicht erkannt.
7. Systemnamen-Liste ist heuristisch; eine Person mit dem Handle «admin» bleibt unerkannt.

## 11. Testvektoren und Referenzprüfer

Vektorabdeckung (Präfix `upu-`):

| Gruppe | IDs | Anzahl |
|---|---|---|
| positiv Profil-URL | p01–p12 | 12 |
| positiv Handle | p13–p19 | 7 |
| positiv Kontext DE/FR/IT/EN | p20–p26 | 7 |
| Umgehung | e01–e06 | 6 |
| negativ | n01–n30 | 30 |
| Grenzfälle Länge, Nicht-ASCII, Klammer | g01–g04 | 4 |

Offset-Kontrolle mit Nicht-ASCII vor dem Treffer: p11, p15, e01, e02, e04. Der Prüfer kontrolliert zusätzlich Schema (genau eines von `text`/`text_parts`, Offsets im Bereich), eindeutige IDs, reservierte E-Mail-Domains und die Fiktionsmarkierung jeder erwarteten Spanne. Die Laufzeit wird mit neun gegnerischen Eingaben zu je rund 64 KiB gemessen (Fehler ab 2 s).

Ausgeführt am 15.12.2026 (Python 3, nur Standardbibliothek):

```text
$ python3 -B spikes/recognizers/contact/username-profile-url/reference.py
vectors: 66 (with expected spans: 33, negative: 33)
  linearity at_run        65536 cp      39.1 ms
  linearity at_name_run   65535 cp      19.3 ms
  linearity dots          65536 cp      55.0 ms
  linearity url_run       65520 cp      34.5 ms
  linearity keyword_run   65534 cp      33.3 ms
  linearity slash_run     65536 cp      22.1 ms
  linearity backticks     65536 cp      20.3 ms
  linearity code_mix      65532 cp      52.0 ms
  linearity one_line      65536 cp      40.7 ms
  linearity decl_lines    65536 cp      33.0 ms
RESULT: OK
$ echo $?
0
```

Befund während der Erstellung: Eine erste Fassung löste Überlappungen paarweise auf und brauchte für «Benutzername: » × 4 681 rund 0.9 s (quadratisch). Die Auflösung arbeitet jetzt mit sortierten Intervallen (binäre Suche); ebenso die Prüfung auf Code-Bereiche und die Zeilenanfangsprüfung für Decorators. Die Zeiten sind Einzelmessungen auf der Entwicklungsumgebung, kein Benchmark.

Prüfziffernverfahren: **keines.** Benutzernamen und Profil-URLs haben keine Prüfziffer; die Plausibilität ergibt sich nur aus Zeichenvorrat, Länge, Hosttabelle und Kontext.

## 12. Offene Punkte

| Nr. | Frage | Optionen | Empfehlung |
|---|---|---|---|
| O1 | Datenklasse für USERNAME/PROFILE_URL | a) CONTACT; b) eigene Klasse ONLINE_ID mit eigener Default-Aktion | a), bis Kunden einen Grund für eine eigene Klasse nennen |
| O2 | Spanne der Profil-URL | a) ganze URL; b) nur Namenssegment, Host bleibt; c) per Policy wählbar | a) im Demo D1, c) als späterer Ausbau |
| O3 | Pflege der Hosttabelle und reservierten Segmente | a) Plattformliste fest im Code; b) versionierte Konfiguration, mandantenseitig ergänzbar | b), mit Prüfung gegen Plattformdokumentation vor Pilot (heute UNVERIFIZIERT) |
| O4 | URL-Token über 2 048 Codepoints | a) ignorieren; b) Risikosignal, Policy entscheidet; c) sperren | b) |
| O5 | Fediverse `@name@host` und Userinfo `user@host` | Abstimmung mit Paket `email` (gleiche Spanne, anderer Typ) und Paket Secrets (Userinfo) | Tie-Breaker USERNAME vor EMAIL bei führendem `@` gemeinsam festlegen |
