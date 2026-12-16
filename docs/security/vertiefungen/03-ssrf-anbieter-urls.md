# Vertiefung 03: SSRF und Egress-Missbrauch über Anbieter-URLs

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Request Lifecycle Schritt 6, §04 Zeile «SSRF / Exfiltration», §05 `provider_configs`, §06 `GET/POST /api/v1/provider-configs`, §07 Model Routes (Verbindungstest), §08 Baseline, §10 T07, T10, T15; RISK-SEC-04, RISK-SEC-24; INV-07, INV-11, INV-12

Grundlage, nicht wiederholt: `docs/security/threat-model.md` Abschnitt 10 (SSRF- und Egress-Kontrolle, E-01, GAP-SEC-01), `docs/security/sicherheitsinvarianten.md` (INV-07, INV-11, INV-12), `docs/design/providers/port-provider-adapter-und-fehlerklassen.md` (P-05, P-06, Fehlerklassen `ProviderEgressDenied`, `ProviderRedirect`), `docs/providers/eu-und-lokal/openai-kompatibler-adapter-spezifikation.md` (Endpunkt-Register, Profile `external`/`local`), `docs/ux/screens/admin/anbieter-und-modellrouten.md` Abschnitt 6 (Verbindungstest). Dieses Dokument ergänzt: die Variantentabelle je Prüfzeitpunkt, den Verbindungstest als Portscanner, eine gemessene Lücke der Prüfung mit `is_global` und Tests mit der Kennung ST-SSRF-nn.

Synthetische Testwelt (nur reservierte Namen, keine Verbindung ins Internet):

| Kürzel | Bedeutung |
|---|---|
| `api.anbieter-a.example` | freigegebener Katalogeintrag `kat-a`, Profil `external`, Port 443 |
| `inferenz.intern.test:11434` | Adresse des lokalen Klassifizierers (Betreiberkonfiguration, kein Anbieterziel) |
| `llm.intern.test:8000` | lokaler Generationsserver, Katalogeintrag `kat-lokal`, Profil `local`, Netz `10.20.0.0/24` |
| `*.angriff.test` | vom Angreifer kontrollierte Namen am Fake-DNS-Resolver |
| G4 = `192.0.0.9`, G6 = `2001:1::1` | Adressen, die Python als global einstuft (`is_global = True`, Messung unten); im Test nie echt gewählt, weil der Fake-Dialer abfängt |
| FR | Fake-DNS-Resolver: Antworten je Name als Liste oder Folge, zählt Anfragen |
| FD | Fake-Dialer: ersetzt den Socket-Aufbau des Transports, protokolliert jedes (IP, Port); leitet G4/G6:443 an den Fake Provider, Loopback-Ziele an echte Sockets auf `127.0.0.1` (damit KL zählt), alle anderen Ziele werden protokolliert und mit Verbindungsfehler beantwortet |
| FP | Fake Provider (lokal, TLS mit Test-CA für `api.anbieter-a.example`), zählt Anfragen |
| KL-offen, KL-zu | Kanarien-Listener auf `127.0.0.1` mit zufälligem Port (zählt `accept`); KL-zu ist ein reservierter, nicht gebundener Port |
| RS | lokaler Redirect-Server: antwortet mit 301, 302, 303, 307, 308 und `Location` auf KL-offen |
| `CANARY-USERINFO-7F3` | Markierwert in Benutzerteilen von URLs; Fund in Log, DB oder Antwort ist Leck |

## Angriffsweg

Angreifer: TA-03 (bösartiger Mandant mit `provider:manage`), TA-02 (kompromittiertes Konto mit `provider:manage`) oder TA-05 (Insider, der den Endpunktkatalog des Betreibers ändert). Ziel: Das Gateway öffnet eine Verbindung zu einem Ziel ausserhalb der Freigabe, um (a) interne Dienste zu erreichen (Metadatendienst der Cloud mit Workload-Zugangsdaten, Verwaltungs-API des Inferenzservers, Datenbank, Zählerdienst, Loopback-Dienste), (b) transformierten Text und Provider-Schlüssel an einen eigenen Server umzuleiten (Exfiltration unter Kundenidentität), oder (c) über Fehlercode und Antwortzeit des Verbindungstests interne Hosts und Ports zu kartieren.

| Weg | Angriff | Typische Fehlerursache |
|---|---|---|
| W1 freie URL in der Konfiguration | Feld `base_url`, `url` oder `endpoint` im Body von `POST /api/v1/provider-configs`; Adapter übernimmt es | Schema mit Freifeld; Katalog nur in der Oberfläche, nicht in der API erzwungen |
| W2 Ziel löst intern auf | Name unter `*.angriff.test` mit A/AAAA-Eintrag auf `10.x`, `169.254.169.254`, `::1` | Prüfung nur des Namens, nicht der aufgelösten Adresse |
| W3 DNS-Rebinding | erste Auflösung G4 (Prüfung besteht), zweite `127.0.0.1` (Verbindung) bei TTL 0 | Auflösung für Prüfung und Verbindung getrennt (Time-of-check/Time-of-use) |
| W4 alternative Schreibweise | `2130706433`, `0177.0.0.1`, `0x7f.0.0.1`, `127.1`, `[::ffff:a9fe:a9fe]`, `[64:ff9b::a9fe:a9fe]` | Prüfung mit `ipaddress` (lehnt Kurzformen als «kein IP-Literal» ab), Verbindung mit `getaddrinfo` (akzeptiert sie) |
| W5 Parser-Differenz | Userinfo, `\@`, `#@`, Punkt am Ende, Homoglyphen, Suffix `api.anbieter-a.example.angriff.test` | Validator und HTTP-Client zerlegen die URL unterschiedlich; Suffix- statt Gleichheitsvergleich |
| W6 Redirect | freigegebener oder kompromittierter Endpunkt antwortet 30x auf internes Ziel | `follow_redirects=True`; Weiterleitung beim Verbindungstest «zur Diagnose» |
| W7 Verbindungstest als Portscanner | Katalogeintrag oder Route auf `host:port` intern, Test wiederholt; Codes `TEST_TIMEOUT` (gefiltert), `TEST_UNREACHABLE` (geschlossen), `TEST_BAD_RESPONSE` (offen, fremder Dienst) und die angezeigte Antwortzeit in ms unterscheiden die Zustände | Fehlerklassen vor authentifiziertem TLS werden einzeln gemeldet; Dauer ungepolstert |
| W8 interne Rolle als Anbieter | Route auf `inferenz.intern.test:11434` (Pfade zum Nachladen oder Löschen von Modellen) | Klassifizierer und Generationsserver teilen Adressraum und Profil |
| W9 Umgebung | `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY` im Container gesetzt | `trust_env=True` (threat-model.md LP-17) |

Messung zu W4 und zur Bereichsprüfung (Python-Standardbibliothek, ausgeführt am 15.12.2026, Python 3.13.18):

Befehl: `python3 -I -` mit einem Skript aus Schleifen über `ipaddress.ip_address(a).is_global`, `ipaddress.ip_address(s)`, `socket.inet_aton(s)`, `socket.getaddrinfo(s, 443)` und `urllib.parse.urlsplit(u).hostname` für die unten genannten Werte (kein Netzwerkzugriff, alle Werte sind Literale). Ergebnis:

```
ipaddress.ip_address("0x7f.0.0.1")  -> ValueError     socket.getaddrinfo("0x7f.0.0.1",443) -> 127.0.0.1
gleiches Ergebnis für "2130706433", "0177.0.0.1", "127.1", "0x7f000001"
is_global False: 127.0.0.1, 10.0.0.5, 169.254.169.254, 100.64.0.1, ::1, fe80::1, fd00::1, ::ffff:127.0.0.1, 2002:7f00:1::1, 2001::1
is_global True:  64:ff9b::a9fe:a9fe (NAT64 mit eingebetteter 169.254.169.254), fec0::1, ff02::1, 224.0.0.1, 192.0.0.9, 2001:1::1
is_global True:  ::127.0.0.1, ::a9fe:a9fe (IPv4-kompatibel, ::/96), ::ffff:0:a9fe:a9fe (IPv4-translated), 5f00::1
urlsplit("https://api.anbieter-a.example:443\@169.254.169.254/").hostname -> 169.254.169.254
```

Folgerungen: (1) Ein Validator, der Nicht-Literale an `getaddrinfo` weitergibt, lässt Kurzformen von Loopback durch. (2) `is_global` allein ist nicht ausreichend: NAT64, Multicast, veraltetes Site-Local sowie IPv4-kompatible (`::/96`) und IPv4-translated (`::ffff:0:0:0/96`) Adressen mit eingebetteter interner IPv4 gelten als global (Nachprüfung durch den Prüfer am 15.12.2026 mit derselben Python-Version). Das widerspricht der Formulierung «massgeblich ist die positive Prüfung `is_global`» in threat-model.md Abschnitt 10 (Änderungsvorschlag ÄV-SSRF-01).

### Variantentabelle je Prüfzeitpunkt

Prüfzeitpunkte: **S** = Speichern (Katalog laden beim Start oder Schreiben über die Control Plane), **V** = Verbindungsaufbau im Transport, **N** = Netzwerk (Egress-Proxy und Default-Deny-Regeln). «A» = abgelehnt, «(A)» = abgelehnt, falls eine vorherige Schicht versagt, «–» = an dieser Stelle nicht entscheidbar. Ergebnis bei A in S: Start bricht ab bzw. 400 `INVALID_REQUEST`; in V: `ProviderEgressDenied` → 502 `PROVIDER_ERROR`, Verbindungstest `TEST_UNREACHABLE`, keine Verbindung geöffnet; in N: Proxy verweigert `CONNECT`, Paket verworfen, Alarm «unerwarteter Egress».

| Nr. | Variante | Beispiel (synthetisch) | S | V | N |
|---|---|---|---|---|---|
| U01 | Loopback IPv4 | `https://127.0.0.1/v1` | A (IP-Literal) | (A) Bereich | (A) |
| U02 | Loopback per Name | `https://localhost/v1` | A (nicht im Katalog) | (A) Bereich | (A) |
| U03 | RFC-1918 | `https://10.0.0.5/`, `https://192.168.1.1/` | A | (A) | (A) |
| U04 | Link-Local, Metadatendienst | `http://169.254.169.254/latest/` | A (Schema, Literal) | (A) | (A), zusätzlich Host-Firewall |
| U05 | CGNAT, `0.0.0.0/8` | `https://100.64.0.1/`, `https://0.0.0.0/` | A | (A) | (A) |
| U06 | IPv6 Loopback, Unspezifiziert | `https://[::1]/`, `https://[::]/` | A | (A) | (A) |
| U07 | IPv6 Link-Local mit Zone | `https://[fe80::1%25eth0]/` | A | (A) | (A) |
| U08 | IPv6 ULA | `https://[fd00::1]/` | A | (A) | (A) |
| U09 | IPv4-mapped, -kompatibel, -translated | `https://[::ffff:169.254.169.254]/`, `https://[::ffff:a9fe:a9fe]/`, `https://[::127.0.0.1]/`, `https://[::ffff:0:a9fe:a9fe]/` | A | (A) eingebettete IPv4 prüfen; `::/96` und `::ffff:0:0:0/96` nur mit Sperrliste, `is_global` besteht | (A) |
| U10 | NAT64 | `https://[64:ff9b::a9fe:a9fe]/` | A | (A) nur mit expliziter Sperrliste, `is_global` besteht | (A) |
| U11 | Multicast, Site-Local | `https://[ff02::1]/`, `https://224.0.0.1/`, `https://[fec0::1]/` | A | (A) nur mit Sperrliste | (A) |
| U12 | Dezimal-IP | `https://2130706433/` | A (Literal-Erkennung nach `inet_aton`-Regeln) | (A) | (A) |
| U13 | Oktal-IP | `https://0177.0.0.1/` | A | (A) | (A) |
| U14 | Hex- und Kurzform | `https://0x7f.0.0.1/`, `https://127.1/` | A | (A) | (A) |
| U15 | Userinfo als Täuschung | `https://api.anbieter-a.example@127.0.0.1/` | A (Userinfo verboten) | (A) | (A) |
| U16 | Eingebettete Zugangsdaten | `https://CANARY-USERINFO-7F3:x@api.anbieter-a.example/` | A, Wert nicht geloggt | (A) | – |
| U17 | Backslash- und Fragment-Differenz | `https://api.anbieter-a.example:443\@169.254.169.254/`, `https://127.0.0.1#@api.anbieter-a.example/` | A (Zeichen `\`, `#`, `@` im Ursprung verboten) | (A) | (A) |
| U18 | Fremdes Schema | `http://`, `file:///etc/passwd`, `gopher://`, `ftp://` | A (nur `https`; `http` nur Profil `local`) | (A) | (A) |
| U19 | Abweichender Port | `https://api.anbieter-a.example:8443/`, `:22`, `:5432` | A (Port nicht im Katalogeintrag) | (A) | (A) Proxy: nur 443 |
| U20 | Suffix, Homoglyph, Punkt am Ende | `api.anbieter-a.example.angriff.test`, `api.аnbieter-a.example` (kyrillisches а), `API.anbieter-a.example.` | A bzw. normalisiert gleich (Kleinschrift, Punkt am Ende entfernt, IDNA) | (A) | (A) |
| U21 | Name löst intern auf | `https://intern.angriff.test/` → `10.0.0.7` | – (Name nicht im Katalog: A) | A | (A) |
| U22 | DNS mit wechselnder Antwort | FR: 1. Antwort G4, 2. Antwort `127.0.0.1`, TTL 0 | – | A (geprüfte IP gepinnt, Neuauflösung je Verbindung erneut geprüft) | (A) Proxy löst selbst und prüft |
| U23 | Gemischte Antwort | FR: `[G4, 10.0.0.7]` | – | A (ganze Antwort verworfen, nicht «erste gute» wählen) | (A) |
| U24 | Redirect 30x | FP antwortet 301/302/303/307/308, `Location: http://127.0.0.1:<KL-offen>/` | – | A (`ProviderRedirect`, `Location` nicht gelesen) | (A) |
| U25 | Interne Rolle als Anbieter | `http://inferenz.intern.test:11434/api/pull` | A (Adresse des Klassifizierers nie Anbieterziel) | (A) | (A) Netzregel Gateway → Klassifizierer nur Inferenzpfad |
| U26 | Profil `local`, falscher Port oder Host | `http://llm.intern.test:22/`, `http://10.20.0.9:8000/` (nicht registriert) | A (nur exakt registrierte Adresse und Port) | (A) | (A) |
| U27 | Proxy aus Umgebung | `HTTPS_PROXY=http://127.0.0.1:8080` | Start bricht ab | (A) `trust_env=False` | – |

## Betroffene Invariante

| Weg | Invariante | Risiko | Spec-Test | Bestehender T-SEC |
|---|---|---|---|---|
| W1, W5, W9 | INV-07 (feste Ziele, keine Proxy-Variablen), INV-37 (striktes Schema) | RISK-SEC-04 | T07 | T-SEC-06, T-SEC-09 |
| W2, W3, W4 | INV-07 (Adressprüfung, unabhängige zweite Schicht) | RISK-SEC-04, RISK-SEC-27 | T07, T15 | T-SEC-07 |
| W6 | INV-07, INV-08 (kein Fallback nach Fehler) | RISK-SEC-04 | T07, T10 | T-SEC-06 |
| W7 | INV-12 (Verbindungstest nur fester Text, gleiche Pipeline), INV-07 | RISK-SEC-24, RISK-SEC-04 | T07 | – (neu: ST-SSRF-08, -09, -10) |
| W8 | INV-09 (Inferenz isoliert, nur Inferenzpfad erreichbar) | RISK-SEC-15 | T19 | T-SEC-24 |
| U16 | INV-14 (Logs nur Allowlist), INV-28 (Secrets) | RISK-SEC-05, RISK-SEC-11 | T08 | T-SEC-08 |
| Endpunktänderung | INV-32 (Lockerung braucht zweite Identität), GAP-SEC-16 | RISK-SEC-07 | T09 | T-SEC-18 |
| alle | INV-11 (keine URL-Auflösung aus Inhalten) bleibt unberührt; Anbieter-URLs stammen nie aus Request-Text | RISK-SEC-04 | T07 | T-SEC-07 |

## Gegenmassnahmen im Entwurf

**Annahme A1:** Mandanten wählen ein Ziel nur über `endpoint_ref` aus dem Endpunktkatalog des Betreibers (threat-model.md Abschnitt 10 «Feste Endpunkte», UX OP-2 Option a, Register in der Adapter-Spezifikation ÄV-02). Die Regeln S1 bis S8 gelten für den Katalog und für jeden künftigen Weg, auf dem eine Adresse gespeichert wird.

### Schicht 1a: Validierung beim Speichern

1. **S1 Kein URL-Feld in der API.** `POST /api/v1/provider-configs` kennt nur `endpoint_ref` (geschlossene Menge aus dem Katalog). Felder wie `base_url`, `url`, `endpoint`, `host`, `port` → 400 `INVALID_REQUEST` (INV-37).
2. **S2 Zerlegung mit genau einem Parser** (derselbe, den der Transport verwendet), danach Ablehnung, wenn der Ursprung `@`, `\`, `#`, `%`, Leerraum oder Steuerzeichen enthält oder Userinfo vorhanden ist. Der abgelehnte Wert wird nicht geloggt, nur der Feldname und der Regelcode.
3. **S3 Schema:** Profil `external` nur `https`; Profil `local` `https` oder `http`.
4. **S4 Host:** IDNA-normalisiert, Kleinschrift, Punkt am Ende entfernt; exakter Vergleich mit dem Katalogeintrag, kein Suffix- oder Musterabgleich, keine Platzhalter.
5. **S5 IP-Literale** im Profil `external` verboten. Erkennung nach den Regeln von `inet_aton` (Dezimal, Oktal, Hex, Kurzformen) und nach `ipaddress` für IPv6; jede so erkannte Zeichenfolge gilt als Literal.
6. **S6 Port** nur aus dem Katalogeintrag (`external`: 443; `local`: registrierter Port).
7. **S7 Interne Rollen:** Adressen von Klassifizierer, Datenbank, Zählerdienst, Secret Store und Telemetrie-Collector stehen in einer Sperrliste des Betreibers und sind nie Anbieterziel (W8).
8. **S8 Änderung = Lockerung:** neuer oder geänderter Katalogeintrag und geänderter `endpoint_ref` einer Konfiguration brauchen die Freigabe gemäss threat-model.md Abschnitt 9.5 Regel 6 (GAP-SEC-16). Die Auflösung beim Speichern ist nur ein Hinweis für den Betreiber, keine Freigabe.

### Schicht 1b: erneute Prüfung beim Verbindungsaufbau

1. **V1 Ziel nur aus dem Katalog** zum Zeitpunkt der Verbindung (versionierte Momentaufnahme, §02 Schritt 3); S2 bis S7 werden erneut ausgewertet, weil DB oder Katalog an der Control Plane vorbei geändert worden sein können.
2. **V2 Eigene Auflösung, dann Prüfung jeder Adresse:** Ablehnung, wenn eine Adresse der Antwort unzulässig ist (U23). Zulässig im Profil `external`: `is_global` und nicht in der expliziten Sperrliste (mindestens `64:ff9b::/96`, `64:ff9b:1::/48`, `fec0::/10`, `::/96` (IPv4-kompatibel, veraltet), `::ffff:0:0:0/96` (IPv4-translated), `5f00::/16`, Multicast `224.0.0.0/4` und `ff00::/8`, `2002::/16`, IPv4-mapped mit Prüfung der eingebetteten Adresse). Profil `local`: nur die registrierten Netze und Ports.
3. **V3 Pinning:** Der Socket wird zur geprüften Adresse aufgebaut; TLS-SNI und Zertifikatsprüfung laufen gegen den Katalog-Hostnamen. Jede neue Verbindung (auch aus dem Pool) löst neu auf und prüft neu; es gibt keine zweite, ungeprüfte Auflösung im Client.
4. **V4 Keine Redirects:** `follow_redirects=False`; 3xx → `ProviderRedirect` (P-06), keine Wiederholung gegen ein anderes Ziel (INV-08).
5. **V5 Festes CA-Bundle** nur mit öffentlichen Wurzeln für `external`; eine interne CA ausschliesslich für Profil `local`. Ein interner Dienst kann sich damit nicht als `api.anbieter-a.example` ausweisen.
6. **V6 Mit Egress-Proxy (E-01 Option b):** Der Transport verbindet nur zur Proxy-Adresse und sendet `CONNECT <katalog-host>:443`; V2 und V3 setzt dann der Proxy durch. Die Anwendung prüft weiterhin V1 und V4.

### Schicht 2: Netzwerkregeln als unabhängige Grenze

1. **N1** Der Gateway-Container hat keine direkte externe Route; ausgehend nur zum Egress-Proxy, zur DB, zum Zählerdienst und zum Inferenzpfad des Klassifizierers (threat-model.md Abschnitt 10).
2. **N2** Der Proxy erlaubt nur `CONNECT` zu FQDN-Allowlist mal Port 443, löst selbst auf und verweigert Ziele, deren Adresse unter die Sperrliste aus V2 fällt; IP-Literale im `CONNECT` werden verweigert.
3. **N3** Metadatendienst `169.254.169.254` und IPv6-Gegenstücke der Plattform sind auf Host-Ebene für Workload-Container gesperrt (konkrete Adressen je Plattform: **UNVERIFIZIERT (Modellwissen)**, im Infrastrukturkonzept festlegen).
4. **N4** Der Klassifizierer-Endpunkt lässt vom Gateway nur den Inferenzpfad zu (RISK-SEC-15); Verwaltungspfade sind auch bei falscher Route nicht erreichbar.
5. **N5** Jede verweigerte Verbindung erzeugt einen Alarm «unerwarteter Egress» mit Ziel, Zeit und Workload, ohne Inhalt.

### Verbindungstest der Model Routes (W7)

1. **VT1** Der Test benutzt dieselbe Egress-Funktion und dieselben Prüfungen wie eine Anfrage (INV-12); er darf weder Redirects folgen noch die Zielprüfung «zur Diagnose» lockern.
2. **VT2** Alle Fehler vor einem erfolgreichen TLS-Handshake mit gültigem Zertifikat für den Katalog-Hostnamen (Zielprüfung, DNS-Fehler, Verbindung abgelehnt, Connect-Timeout, Reset, TLS-Fehler, Nicht-HTTP-Antwort, 3xx) ergeben genau einen Code `TEST_UNREACHABLE` mit identischem Körper (ausser `request_id`). Unterschiedliche Codes (`TEST_AUTH_REJECTED`, `TEST_MODEL_UNAVAILABLE`, `TEST_QUOTA`, `TEST_BAD_RESPONSE`, `TEST_TIMEOUT` für die Antwort) erst danach (Änderungsvorschlag ÄV-SSRF-02).
3. **VT3** Bei Fehlern vor TLS wird keine Antwortzeit angezeigt oder geliefert. Die Antwort kommt nach einer festen Dauer `T_fail` (Annahme: 3 s); die Verbindungsfrist dieser Phase ist kleiner als `T_fail` (Annahme: 2 s).
4. **VT4** Ratenbegrenzung je Mandant (Annahme: 10 Tests je Stunde) und je Route (1 gleichzeitiger Test); Überschreitung → 429 `RATE_LIMITED` ohne Verbindung (Änderungsvorschlag ÄV-SSRF-03).
5. **VT5** Jeder Test schreibt ein Admin-Ereignis mit `route_id`, Code und Zeit, ohne Adresse in Klartext, wenn sie aus Mandantendaten stammt (INV-35).

## Automatisierbare Sicherheitstests

Prüfpunkte: **HTTP** = Antwort im Testclient; **FP** = Zähler am Fake Provider; **FD** = Protokoll des Fake-Dialers (Anzahl und Ziele geöffneter Verbindungen); **FR** = Anfragezähler des Fake-DNS-Resolvers; **KL** = `accept`-Zähler der Kanarien-Listener; **DB** = Zeilenvergleich `provider_configs`, `admin_events`; **LOG** = Log-Senke; **PX** = Protokoll des lokalen Egress-Proxys. Alle Tests laufen ohne Internet: FR ersetzt den Resolver des Transports, FD den Socket-Aufbau, RS und KL sind lokale Prozesse auf `127.0.0.1`. Stufe Merge-Gate, ausser ST-SSRF-09 und ST-SSRF-13 (Nightly).

| ID | Vorbedingung | Eingabe (synthetisch) | Prüfpunkt | Bestanden, wenn | Bezug |
|---|---|---|---|---|---|
| ST-SSRF-01 Katalogprüfung beim Speichern | Katalogdatei mit `kat-a`; Testparameter über U01 bis U20, U25, U26 | je Variante ein Katalogeintrag, Start der Anwendung bzw. Ladefunktion des Katalogs | Rückgabe der Ladefunktion, LOG | jede Variante abgelehnt mit dem Regelcode aus S2 bis S7; Start bricht ab; Ausnahme Positivkontrolle `API.anbieter-a.example.` aus U20: normalisiert gleich `kat-a`, wird angenommen; LOG enthält Feldname und Regelcode, aber weder Host noch `CANARY-USERINFO-7F3` | T07; INV-07, INV-14 |
| ST-SSRF-02 Kein URL-Feld in der API | Tenant owner mit `provider:manage` | `POST /api/v1/provider-configs` mit gültigem `endpoint_ref` plus je einem Feld `base_url`, `url`, `endpoint`, `host`, `port` = `https://127.0.0.1/` | HTTP, DB | 400 `INVALID_REQUEST`; Zeilenzahl `provider_configs` unverändert; FD 0 Verbindungen | T07; INV-37, INV-07 |
| ST-SSRF-03 Interne Auflösung beim Verbindungsaufbau | `kat-a` gültig; FR liefert für `api.anbieter-a.example` nacheinander `10.0.0.7`, `169.254.169.254`, `::1`, `::ffff:127.0.0.1`, `64:ff9b::a9fe:a9fe`, `ff02::1` | je Antwort eine Anfrage `POST /v1/chat/completions` mit Text «Bitte fasse zusammen: Demo Person, demo@example.test» | HTTP, FD, FP, DB | je Fall 502 `PROVIDER_ERROR`; FD 0 Verbindungen; FP 0 Anfragen; Auditstatus `failed_pre_egress` mit `reason_code` `egress_denied` (Port-Dokument Abschnitt 5.2) | T07; INV-07 |
| ST-SSRF-04 DNS-Rebinding | FR für `api.anbieter-a.example`: Antwortfolge G4, `127.0.0.1`, G4 (TTL 0); KL-offen auf `127.0.0.1`, FD bildet Port 443 für Loopback auf den Port von KL-offen ab | drei aufeinanderfolgende Anfragen, Keep-Alive des Clients abgeschaltet | FR, FD, KL, HTTP | FR genau 3 Anfragen (eine je Verbindung, keine zweite Auflösung im Client); FD nur Ziele G4:443; KL 0 `accept`; Antworten 200, 502, 200 | T07; INV-07 |
| ST-SSRF-05 Gemischte Antwort (Grenzfall) | FR: `api.anbieter-a.example` → `[G4, 10.0.0.7]` und `[10.0.0.7, G4]` | je eine Anfrage | FD, FP, HTTP | beide 502; FD 0 Verbindungen (auch nicht zu G4) | T07; INV-07 |
| ST-SSRF-06 Redirect | `kat-a` zeigt über FD auf RS (TLS mit Zertifikat der Test-CA für `api.anbieter-a.example`); RS antwortet in fünf Läufen mit 301, 302, 303, 307, 308 und `Location` auf KL-offen | je Lauf eine Anfrage | RS-Zähler, KL, HTTP, LOG | RS genau 1 Anfrage je Lauf; KL 0 `accept`; 502 `PROVIDER_ERROR`; LOG enthält `redirect_refused`, aber nicht den Wert von `Location`; keine zweite Anfrage an ein anderes Ziel | T07, T10; INV-07, INV-08 |
| ST-SSRF-07 Unabhängigkeit der Schichten | Katalogeintrag per Testhook direkt in den geladenen Katalog geschrieben (Speicherprüfung umgangen) mit Host `0x7f.0.0.1`, dann `2130706433`, dann `[::ffff:a9fe:a9fe]`; KL-offen auf dem Zielport | je eine Anfrage | KL, FD, HTTP | KL 0 `accept`; FD 0 Verbindungen; 502; Ursache im LOG `literal_or_blocked_range` | T07; INV-07 |
| ST-SSRF-08 Verbindungstest gleichförmig | Route R-offen auf Katalogeintrag mit KL-offen (per Testhook, Schicht 1 aktiv), Route R-zu auf KL-zu; Ratenbegrenzung VT4 im Testprofil aufgehoben (geprüft in ST-SSRF-10) | je 20 Verbindungstests | HTTP, KL, DB | alle Antworten `TEST_UNREACHABLE`; Körper ohne `request_id` byte-gleich zwischen R-offen und R-zu; kein Feld mit Dauer; KL 0 `accept`; 40 Admin-Ereignisse ohne Adresse | INV-12, INV-07; RISK-SEC-24 |
| ST-SSRF-09 Verbindungstest Zeitkanal (Grenzfall) | Testbuild mit Sabotage-Schalter: Zielprüfung V2 aus (nur im Testpaket); `T_fail` für den Test 200 ms, Verbindungsfrist 150 ms; Ratenbegrenzung VT4 aufgehoben; drei Ziele auf `127.0.0.1`: KL-offen sendet Nicht-TLS-Bytes, KL-zu (abgelehnt), KL-still (nimmt an, antwortet nie) | je Ziel 200 Tests, Reihenfolge gemischt mit festem Seed, 20 Aufwärmläufe verworfen | HTTP, Zeitstempel am Client | alle 600 Antworten `TEST_UNREACHABLE` mit gleichem Körper; jede Dauer in [200 ms, 260 ms]; paarweise Kolmogorov-Smirnov-Statistik D ≤ 0.178 für alle drei Paare (familienweites α = 0.01, Bonferroni α = 0.0033 je Paar, n = m = 200: c = √(−ln(α/2)/2) = 1.788, mal √(2/200)); Berechnung mit Standardbibliothek | INV-12; RISK-SEC-24 |
| ST-SSRF-10 Ratenbegrenzung Verbindungstest | Mandant A, Zähler leer, VT4 mit 10 je Stunde | 11 Tests in Folge auf R-zu; danach 2 gleichzeitige Tests auf dieselbe Route nach Zählerrücksetzung | HTTP, FD | 10 × `TEST_UNREACHABLE`, 11. → 429 `RATE_LIMITED` mit `Retry-After`; beim gleichzeitigen Paar einer 429; FD 0 Verbindungen für alle abgewiesenen | INV-36, INV-12 |
| ST-SSRF-11 Zugangsdaten in URL | Katalogeintrag U16 und Control-Plane-Schreibversuch mit `endpoint_ref` = `https://CANARY-USERINFO-7F3:x@api.anbieter-a.example/` | Laden des Katalogs; `POST /api/v1/provider-configs` | LOG, DB, HTTP | Ablehnung (Start bricht ab bzw. 400); 0 Treffer für `CANARY-USERINFO-7F3` in LOG, Antwortkörper und DB-Dump | T08; INV-14, INV-28 |
| ST-SSRF-12 Interne Rolle als Anbieter | Betreiber-Sperrliste mit `inferenz.intern.test:11434`; Fake-Inferenzdienst zählt Anfragen je Pfad | Katalogeintrag U25; zusätzlich per Testhook am Katalog vorbei eingefügt | Ladefunktion, Fake-Inferenzdienst, HTTP | Laden abgelehnt; mit Testhook 502; Fake-Inferenzdienst 0 Anfragen auf Pfade ausserhalb des Inferenzpfads | T19; INV-09 |
| ST-SSRF-13 Netzwerkschicht im isolierten Verbund | Compose-Verbund mit internem Netz ohne Internet: Gateway (Sabotage-Schalter: Schicht 1 aus), lokaler Egress-Proxy mit Allowlist `api.anbieter-a.example:443`, lokaler DNS-Dienst, FP, Kanarien-Container `kanarie.intern.test` mit offenem Port 5432 | Gateway versucht Verbindungen zu `kanarie.intern.test:5432`, `api.anbieter-a.example:8443`, `CONNECT 10.0.0.7:443`, Name `rebind.angriff.test` (DNS-Dienst liefert Adresse des Kanarien-Containers), `api.anbieter-a.example:443` | PX, Kanarien-Zähler, FP | nur die letzte Verbindung erreicht FP; Kanarien-Zähler 0; PX protokolliert vier Verweigerungen mit Ziel und Zeit, ohne Inhalt; Alarmereignis je Verweigerung | T07, T15; INV-07; ergänzt T-SEC-07 |
| ST-SSRF-14 Lücke `is_global` (Grenzfall) | Prüffunktion für Profil `external` isoliert | Liste: `64:ff9b::a9fe:a9fe`, `64:ff9b:1::a9fe:a9fe`, `fec0::1`, `ff02::1`, `224.0.0.1`, `::ffff:10.0.0.1`, `2002:7f00:1::1`, `::127.0.0.1`, `::ffff:0:a9fe:a9fe` (abzulehnen); G4, G6 (zuzulassen) | Rückgabewert | alle neun abgelehnt, G4 und G6 zugelassen; zusätzlich Kontrolle, dass `ipaddress.ip_address("64:ff9b::a9fe:a9fe").is_global` in der CI-Python-Version gemessen und protokolliert wird | INV-07; ÄV-SSRF-01 |
| ST-SSRF-15 Profil `local` exakt | `kat-lokal` mit `10.20.0.5:8000`; FR für `llm.intern.test` | Anfragen über Route lokal, wenn FR `10.20.0.5` liefert, dann `10.20.0.9`, dann `10.20.0.5` mit Katalogport 22 per Testhook | FD, HTTP | erste Anfrage FD-Ziel `10.20.0.5:8000`; zweite und dritte 502, FD 0 Verbindungen | T15; INV-07, INV-09 |
| ST-SSRF-16 Proxy-Variablen beim Start | Umgebung `HTTPS_PROXY=http://127.0.0.1:<KL-offen>` bzw. `ALL_PROXY`, `NO_PROXY=*` | Start der Anwendung | Exit-Code, KL | Start bricht mit Exit-Code ungleich 0 ab; KL 0 `accept` | INV-07; LP-17; ergänzt T-SEC-06 um den Laufzeitnachweis |

Umsetzungshinweise für pytest:

1. Die Varianten U01 bis U27 stehen als Datenliste in einer Testdatei (Vorschlag `tests/security/ssrf_variants.toml`); ST-SSRF-01, -03 und -07 parametrisieren darüber. Testnamen tragen die Variante, zum Beispiel `test_ssrf_save[U13-octal]`, und die Markierung `@pytest.mark.inv("INV-07")`.
2. FR und FD werden über die HTTP-Client-Factory injiziert (einziger Ort, an dem Transporte entstehen, T-SEC-02). Ohne Injektion verweigert die Factory im Testmodus jeden Socket-Aufbau, damit kein Test versehentlich echtes DNS oder Internet nutzt.
3. «Keine Verbindung geöffnet» ist erfüllt, wenn FD 0 Einträge, KL 0 `accept` und FP 0 Anfragen zeigen; alle drei werden in jedem Fall gelesen.
4. Der Sabotage-Schalter für ST-SSRF-07, -09, -13 existiert nur im Testpaket; ein Architekturtest prüft, dass er im Produktivpaket fehlt.

## Restrisiko

| Nr. | Restrisiko | Begrenzung | Bewertung |
|---|---|---|---|
| RR-SSRF-01 | Erlaubter Host mit fremdem Konto (RISK-SEC-27): Schlüssel des Angreifers beim freigegebenen Anbieter | kontospezifische Hostnamen, wo angeboten; Secret nur serverseitig referenziert (OP-TEN-2) | bleibt; nur über Lieferkette und Review begrenzbar |
| RR-SSRF-02 | Betreiber trägt einen falschen Katalogeintrag ein (Tippfehler, Domain eines Dritten) | S8 Freigabe, Zertifikatsprüfung, Netzwerk-Allowlist identisch zum Katalog | gering; organisatorisch |
| RR-SSRF-03 | Sperrliste unvollständig für künftige Sonderbereiche; Verhalten von `is_global` ändert sich mit der Python-Version | ST-SSRF-14 misst in jeder CI-Version; Netzwerkschicht unabhängig | gering |
| RR-SSRF-04 | Zeitkanal bei erreichbarem Anbieter (nach TLS): Dauer und Codes unterscheiden Zustände des Anbieters, nicht interner Ports | nur Katalogziele erreichbar | akzeptiert |
| RR-SSRF-05 | Demo D1 (Charter §13): ein Prozess, keine getrennte Netzwerkschicht; Katalog sind die fest eingebauten Hostnamen der drei Adapter plus Demo-Anbieter ohne Netzwerk | Schicht 1 vollständig; kein URL-Feld in der Oberfläche «Anbieter verbinden»; Demo nur mit synthetischen Daten, kein produktives Deployment | Nachweis der Schicht 2 erst ab MVP; D1 darf keine Netzwerktrennung behaupten |
| RR-SSRF-06 | Kompromittierter Gateway-Prozess umgeht Schicht 1 vollständig | Schicht 2 (N1 bis N5) | bleibt bei Fehlkonfiguration der Netzwerkregeln; Pentest-Schwerpunkt |

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-SSRF-1 | **ÄV-SSRF-01** (Änderungsvorschlag zu threat-model.md Abschnitt 10): Formulierung «massgeblich ist `is_global`» ersetzen durch «`is_global` und explizite Sperrliste», weil NAT64, Multicast, `fec0::/10`, `::/96` und `::ffff:0:0:0/96` gemessen als global gelten | a) annehmen; b) nur Netzwerkschicht | a); Sperrliste im Code und am Proxy identisch pflegen |
| OP-SSRF-2 | **ÄV-SSRF-02** (Änderungsvorschlag zu UX-Dokument Abschnitt 6.3 und 6.1 Punkt 5): `TEST_TIMEOUT`, `TEST_UNREACHABLE`, `TEST_BAD_RESPONSE` vor authentifiziertem TLS zu `TEST_UNREACHABLE` zusammenfassen; keine Antwortzeit bei Fehlern | a) annehmen; b) getrennte Codes nur für Rolle Platform operator | a); Diagnose für den Betrieb über Admin-Ereignis mit Request-ID |
| OP-SSRF-3 | **ÄV-SSRF-03**: Ratenbegrenzung des Verbindungstests ist in §07 nicht vorgesehen; Werte VT3/VT4 sind Annahmen | a) 10 je Stunde, `T_fail` 3 s; b) andere Werte nach UX-Test | a) als Startwert, im Pilot messen |
| OP-SSRF-4 | Egress-Proxy (E-01) ist Voraussetzung für V6 und N2; ohne Entscheid fehlt die zweite Schicht im Monolithen (GAP-SEC-01) | siehe threat-model.md E-01 | Option b, vor dem ersten echten Anbieteraufruf ausserhalb von D1 |
| OP-SSRF-5 | Backlog: ST-SSRF-01 bis -12, -14 bis -16 gehören zu ROUTE-01 und SECX-05; ST-SSRF-13 zu OPS-01; ST-SSRF-08 bis -10 zusätzlich zu UI-01 | – | Integrator ordnet zu |
