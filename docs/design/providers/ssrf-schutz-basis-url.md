# Schutz vor SSRF bei konfigurierbaren Basis-URLs

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §01 P05, §02 Request Lifecycle Schritt 6 und Trust Boundaries, §03 «Lokale Route ist keine pauschale Ausnahme», §04 SSRF / Exfiltration und Rollen und Rechte, §05 `provider_configs.endpoint_ref`, §06 `provider-configs` (`provider:manage`) und Fehlervertrag, §07 Model Routes, §09 «Vor Providerfreigabe dokumentieren», T07, T15; INV-07, INV-11, INV-12; Charter §13 (Demo D1)

## 1. Zweck und Abgrenzung

Dieses Dokument legt fest, wie das Gateway verhindert, dass eine konfigurierbare Basis-URL eines Anbieter-Endpunkts (OpenAI-kompatibler externer Endpunkt, lokaler Inferenzserver; P05) zu Anfragen an interne Dienste, Metadaten-Endpunkte oder nicht freigegebene Hosts führt.

| Thema | Hier | Woanders |
|---|---|---|
| Validierung bei Anlage, Prüfung zur Verbindungszeit, Regel für die lokale Route, Freigabeprozess, Angriffsfälle | ja | – |
| Zonen, Egress-Proxy, Firewall, Erlaubnisliste ausgehender Hosts (R-EG-01 bis R-EG-10) | nur Verweis | `docs/design/platform/ops/netzwerkgrenzen-und-egress.md` |
| Port, Regeln P-05/P-06, Fehlerklassen `ProviderEgressDenied`, `ProviderRedirect` | übernommen | `docs/design/providers/port-provider-adapter-und-fehlerklassen.md` |
| Endpunkt-Register, Profile `external`/`local`, ÄV-01 (Klartext auf Loopback) | übernommen | `docs/providers/eu-und-lokal/openai-kompatibler-adapter-spezifikation.md` |
| Zurücksetzen der Freigabe bei Änderung (RC-03) | übernommen | `docs/design/providers/routing-und-ausweichregeln.md` |

Grundsatz G1: Die Basis-URL stammt nie aus einer Anfrage der Datenebene. Sie entsteht ausschliesslich als freigegebener Eintrag im Endpunkt-Register und wird über `provider_configs.endpoint_ref` referenziert (§02 Schritt 6 «kein Client-URL-Feld»). Ein Feld `base_url`, `api_base`, `url` oder ein Header mit Zieladresse in `POST /v1/chat/completions` ist ein unbekanntes Feld und führt zu 400 `INVALID_REQUEST` ohne Verbindung (§06).

Grundsatz G2: Die drei Schichten sind unabhängig. Jede muss für sich allein einen Angriff aus Abschnitt 7 stoppen können; keine Schicht verlässt sich darauf, dass eine andere bereits geprüft hat.

| Schicht | Zeitpunkt | Durchsetzung | Abschnitt |
|---|---|---|---|
| S-A Anlage | Antrag und Freigabe in der Control Plane | Validierungsablauf V-01 bis V-14 | 3 |
| S-B Verbindung | jeder Verbindungsaufbau im Router | Transport mit Adressbindung, keine Redirects | 4 |
| S-C Netzwerk | dauerhaft | Egress-Proxy, Firewall, getrennte Netze | 4.3, Verweis |

Annahme A1: Ein Mandanten-Administrator gibt eine neue Basis-URL nicht frei ein, sondern stellt einen Antrag. Die UX-Spezifikation sieht für den Betrieb kein freies URL-Feld vor, nur die Auswahl aus geprüften Endpunkten (`ux/screens/admin/anbieter-und-modellrouten.md`, Regel 6). Das Antragsformular ist der einzige Ort, an dem eine URL als Text eingegeben wird; sie wird erst nach V-01 bis V-14 und Freigabe (Abschnitt 6) zu einem Register-Eintrag.

## 2. Begriffe

| Begriff | Bedeutung |
|---|---|
| Profil `external` | Endpunkt im Internet, Verbindung nur über die Egress-Policy des Routers |
| Profil `local` | Inferenzserver im privaten Netz des Kunden oder der Plattform, nie über den Egress-Proxy |
| Sperrliste | Menge der Adressbereiche aus Abschnitt 3.2, gilt für `external` ohne Ausnahme |
| interne Allowlist | Deployment-Konfiguration `local_endpoint_allowlist` mit exakten Einträgen für `local` (Abschnitt 5) |
| geprüfte Adresse | IP-Adresse, die in derselben Verbindungsvorbereitung aufgelöst und gegen Sperrliste bzw. interne Allowlist geprüft wurde |

## 3. Schicht S-A: Validierung bei Anlage

### 3.1 Validierungsablauf

Die Schritte laufen in dieser Reihenfolge. Der erste Fehler beendet den Ablauf mit dem genannten Grundcode; es gibt keine Reparatur und keinen «besten Versuch».

| Nr. | Prüfung | Regel | Grundcode bei Fehler |
|---|---|---|---|
| V-01 | Eingabeform | Höchstens 512 Zeichen; nur druckbare ASCII-Zeichen oder Unicode im Hostteil; keine Leer-, Steuer- oder Null-Zeichen, kein `\` (Backslash) | `url_invalid_chars` |
| V-02 | Strenges Parsen | Zerlegung nach RFC 3986 in Schema, Authority, Pfad, Query, Fragment. Zusätzlich Parser-Gegenprobe: der Hostname aus dem strengen Parser muss mit dem des HTTP-Clients übereinstimmen, sonst Abweichung | `url_unparseable`, `url_parser_mismatch` |
| V-03 | Schema | Nach Kleinschreibung genau `https`. Profil `local`: `https`; `http` nur, wenn ÄV-01 angenommen und der Eintrag Loopback auf demselben Host ist | `scheme_not_https` |
| V-04 | Kein userinfo | Die Authority enthält kein `@`, auch nicht prozentkodiert (`%40`) | `userinfo_present` |
| V-05 | Host-Normalisierung | Kleinschreibung; IDNA in A-Label umwandeln; abschliessenden Punkt entfernen; Labels 1 bis 63 Zeichen, gesamt höchstens 253; nur `a-z`, `0-9`, `-`; keine Prozentkodierung im Host | `host_invalid` |
| V-06 | Kein IP-Literal (Profil `external`) | Abgelehnt werden IPv4 in Punktnotation, IPv6 in Klammern und jede rein numerische oder hexadezimale Hostform (`2130706433`, `0x7f.1`, `127.1`, `0177.0.0.1`). Prüfregel: Host besteht nur aus Ziffern, Punkten und `0x`-Präfixen, oder das letzte Label ist rein numerisch | `host_ip_literal` |
| V-07 | Namens-Sperrliste (Profil `external`) | Abgelehnt: `localhost` und `*.localhost`, `*.local`, `*.internal`, `*.home.arpa`, `*.in-addr.arpa`, `*.ip6.arpa`, `*.invalid`, `*.test` (ausser in `ci`, Abschnitt 7.1) sowie jeder Dienstname und jede Domäne des eigenen Deployments | `host_denied_name` |
| V-08 | Port-Allowlist | Profil `external`: nur 443 (ausdrücklich oder implizit). Profil `local`: nur der Port des passenden Eintrags der internen Allowlist | `port_not_allowed` |
| V-09 | Pfad | Pfadpräfix nach RFC 3986 Abschnitt 5.2.4 normalisieren; abgelehnt, wenn das Original `.`- oder `..`-Segmente, `%2e`, `%2f`, `%5c` oder doppelte `/` enthält; höchstens 128 Zeichen; keine Query, kein Fragment. Das Gateway hängt nur das feste Suffix `/chat/completions` an | `path_invalid`, `query_or_fragment` |
| V-10 | Kanonische Form | Neu aufgebaut als `https://<host>[:<port>]<pfadpräfix>`; nur diese Form wird gespeichert und angezeigt. Das Original wird nach der Prüfung verworfen | – |
| V-11 | Egress-Erlaubnisliste | Profil `external`: `host:443` muss in der Erlaubnisliste der Umgebung stehen (R-EG-01). Fehlt der Eintrag, wird ein Änderungsantrag an den Plattformbetrieb erzeugt; der Antrag bleibt `pending_platform` | `egress_not_listed` |
| V-12 | DNS-Auflösung | A- und AAAA-Records über den konfigurierten Resolver (Profil `external`: über den Resolver des Egress-Proxys). Höchstens 8 CNAME-Stufen. Keine Antwort, NXDOMAIN, SERVFAIL oder Zeitüberschreitung (2 s) führt zur Ablehnung | `dns_failed` |
| V-13 | Adressprüfung | Profil `external`: jede aufgelöste Adresse gegen die Sperrliste 3.2; eine einzige gesperrte Adresse lehnt den ganzen Antrag ab (keine Filterung). Profil `local`: jede Adresse muss im Eintrag der internen Allowlist liegen (Abschnitt 5) | `address_blocked`, `address_not_in_local_allowlist` |
| V-14 | TLS-Probe | Ein TLS-Handshake über den Transport aus Abschnitt 4, ohne HTTP-Anfrage und ohne Nutzdaten; Zertifikat gültig für den Host, TLS 1.2 oder höher. Kein Verbindungstest mit Text vor der Freigabe | `tls_failed` |

Nach V-14 erhält der Antrag den Status `validated` und den Prüfnachweis `validation_digest` (SHA-256 über kanonische URL, Profil, aufgelöste Adressen und Version der Sperrliste). Der Nachweis enthält keine Secrets.

Annahme A2: Die Parser-Gegenprobe in V-02 ist nötig, weil verbreitete Parser Sonderfälle verschieden lesen. Nachgewiesen für die Standardbibliothek (Abschnitt 7.2): `urllib.parse.urlsplit` liest bei `https://api.provider.example\@10.0.0.5/v1` den Host `10.0.0.5`, während Parser nach WHATWG-Standard den Backslash als `/` behandeln (UNVERIFIZIERT (Modellwissen) für die WHATWG-Seite). V-01 schliesst den Backslash deshalb schon vorher aus.

### 3.2 Sperrliste der Adressbereiche

Gesperrt wird der vollständige Inhalt der IANA-Register für IPv4- und IPv6-Sonderadressen, wie in `netzwerkgrenzen-und-egress.md` Abschnitt 6 (Quellen dort, abgerufen am 15.12.2026). Für dieses Dokument verbindlich sind mindestens:

| Kategorie | IPv4 | IPv6 |
|---|---|---|
| Unspezifiziert, «This network» | `0.0.0.0/8` | `::/128` |
| Loopback | `127.0.0.0/8` | `::1/128` |
| Privat / Unique-Local | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | `fc00::/7` |
| Shared Address Space (CGNAT) | `100.64.0.0/10` | – |
| Link-local, einschliesslich Metadaten-Endpunkt `169.254.169.254` | `169.254.0.0/16` | `fe80::/10` |
| Dokumentation, Benchmarking, Protokollzuweisungen | `192.0.0.0/24`, `192.0.2.0/24`, `198.18.0.0/15`, `198.51.100.0/24`, `203.0.113.0/24` | `2001:db8::/32`, `3fff::/20`, `2001::/23` |
| Übergangsmechanismen mit eingebetteter IPv4 | – | `::ffff:0:0/96`, `64:ff9b::/96`, `64:ff9b:1::/48`, `2002::/16` |
| Multicast, reserviert, Broadcast | `224.0.0.0/4`, `240.0.0.0/4`, `255.255.255.255/32` | `ff00::/8` |

Regeln zur Sperrliste:

1. **SL-01** Adressen mit eingebetteter IPv4 (IPv4-mapped, NAT64, 6to4, Teredo) werden zusätzlich auf die eingebettete IPv4-Adresse zurückgeführt und diese wird ebenfalls geprüft (R-EG-09).
2. **SL-02** Die Sperrliste ist eine Deployment-Konfiguration mit Version und Prüfsumme. Ein Mandant kann sie weder einsehen noch ändern.
3. **SL-03** Die Adressen der eigenen Infrastruktur (Datenbank, Valkey, Klassifizierer, Proxy, Management) sind über die privaten Bereiche gesperrt. Zusätzlich führt die Startprüfung sie als ausdrückliche Einträge, damit eine Fehlkonfiguration mit öffentlichen Adressen erkannt wird.
4. **SL-04** Metadaten-Endpunkte werden nicht über Namen, sondern über Adressen gesperrt; Hoster-spezifische weitere Adressen sind je Hoster zu ergänzen (UNVERIFIZIERT (Modellwissen), siehe OP-3).

## 4. Schicht S-B: Prüfung zur Verbindungszeit

### 4.1 Regeln

1. **VZ-01 Ziel nur aus dem Register.** Der Router bildet Host, Port und Pfad ausschliesslich aus dem Register-Eintrag hinter `endpoint_ref` in der versionierten Momentaufnahme (§02 Schritt 3, P-05). Die Prüfsumme des Registers wird beim Laden verglichen.
2. **VZ-02 Statische Nachprüfung.** V-01 bis V-10 laufen bei jedem Laden des Registers erneut auf der gespeicherten kanonischen URL. Eine manipulierte Datenbank- oder Registerzeile wird so vor der ersten Verbindung erkannt; die Route wird `unavailable`.
3. **VZ-03 Auflösen, prüfen, binden.** Für jede neue TCP-Verbindung: Namen genau einmal auflösen, alle Adressen nach V-13 prüfen, eine geprüfte Adresse wählen und die Verbindung zu **genau dieser IP** öffnen. TLS-SNI und HTTP-Header `Host` tragen den Hostnamen; das Zertifikat wird gegen den Hostnamen geprüft. Es gibt keine zweite Namensauflösung durch Bibliothek oder Betriebssystem (Schutz gegen DNS-Rebinding).
4. **VZ-04 Betrieb über Egress-Proxy.** Läuft Profil `external` über den Egress-Proxy, löst der Proxy auf und setzt VZ-03 durch (R-EG-06). Der Router prüft dann nur, dass die Proxy-Adresse der konfigurierten entspricht, und sendet `CONNECT host:443` mit dem kanonischen Hostnamen, nie mit einer IP.
5. **VZ-05 Keine Redirects.** HTTP-Client mit `follow_redirects=False`. Jeder Status 3xx ist `ProviderRedirect`; der Wert von `Location` wird weder gelesen noch protokolliert (P-06). `Alt-Svc` wird ignoriert, `http2=False`, kein Protokollwechsel.
6. **VZ-06 Keine Umgebung.** `trust_env=False`: Variablen wie `HTTPS_PROXY`, `NO_PROXY` oder `SSL_CERT_FILE` verändern Ziel und Vertrauensanker nicht (INV-07). Proxy und CA-Bündel kommen nur aus dem Register.
7. **VZ-07 Verbindungsalter.** Wiederverwendete Verbindungen bleiben an die geprüfte IP gebunden. Höchstalter einer Verbindung 300 s (Annahme A3), danach neuer Aufbau mit VZ-03.
8. **VZ-08 Adresswechsel.** Profil `external`: eine andere Adresse als bei der Anlage ist zulässig (Anbieter wechseln Adressen), solange sie die Sperrliste besteht. Profil `local`: jede Adresse muss im Eintrag der internen Allowlist liegen.
9. **VZ-09 Fehlerfolge.** Jede Verletzung von VZ-01 bis VZ-08 vor dem ersten Anfragebyte ergibt `ProviderEgressDenied`, 502 `PROVIDER_ERROR` mit `provider_dispatched=false`, Grundcode `egress_denied` und Alarm «Unerwarteter Egress». Keine Wiederholung, keine Ausweichroute (INV-08).

Annahme A3: 300 s Verbindungsalter ist ein Startwert. Kürzer bedeutet häufigere TLS-Handshakes, länger eine längere Bindung an eine Adresse nach DNS-Änderung beim Anbieter.

Annahme A4: Die Adressbindung in VZ-03 lässt sich mit `httpx` über einen eigenen Transport bzw. ein eigenes Netzwerk-Backend der darunterliegenden Bibliothek umsetzen. Das ist nicht geprüft (UNVERIFIZIERT (Modellwissen)) und im Spike zu ROUTE-01 nachzuweisen. Wird der Nachweis nicht erbracht, ist VZ-04 (Proxy setzt die Bindung durch) für Profil `external` Pflicht.

### 4.2 Ablauf

```mermaid
sequenceDiagram
  participant R as Router
  participant D as Resolver
  participant P as Anbieter-Endpunkt
  R->>R: VZ-01/VZ-02 Register-Eintrag laden und statisch prüfen
  R->>D: A/AAAA für kanonischen Host (einmal)
  D-->>R: Adressliste
  R->>R: VZ-03 jede Adresse gegen Sperrliste bzw. interne Allowlist
  alt eine Adresse gesperrt
    R-->>R: ProviderEgressDenied, keine Verbindung
  else alle geprüft
    R->>P: TCP zu geprüfter IP, TLS mit SNI = Host
    P-->>R: Antwort
    R->>R: VZ-05 Status 3xx → ProviderRedirect, Location verworfen
  end
```

### 4.3 Schicht S-C: Netzwerkregeln (Verweis)

Die Netzwerkschicht greift auch dann, wenn S-A und S-B fehlerhaft implementiert sind. Verbindlich sind R-EG-01 bis R-EG-10 aus `netzwerkgrenzen-und-egress.md`, insbesondere: nur der Router hat einen Pfad zum Egress-Proxy; der Proxy tunnelt nur `CONNECT host:443` für gelistete Hosts, lehnt IP-Literale ab und prüft aufgelöste Adressen gegen dieselbe Sperrliste; die Firewall verwirft Verkehr zu `169.254.169.254` aus allen Bridges; Container ausser dem Proxy lösen keine externen Namen auf. Die lokale Route nutzt ein eigenes Netz und nie den Egress-Proxy (Abschnitt 5).

## 5. Getrennte Regel für die lokale Route

Die lokale Route ist **keine Ausnahme von der Sperrliste**, sondern hat eine eigene, abschliessende Allowlist. Für Profil `external` gilt die Sperrliste immer, auch für Adressen, die in der internen Allowlist stehen.

1. **LR-01 Interne Allowlist.** `local_endpoint_allowlist` ist Deployment-Konfiguration (Review wie das Register, nicht über die Control Plane änderbar). Jeder Eintrag: `entry_id`, `host` (Name), `port`, `cidr` (höchstens `/32` bzw. `/128`, Annahme A5), `tls_ca_ref`, `deployment_variant`.
2. **LR-02 Exakte Übereinstimmung.** Ein Endpunkt mit Profil `local` ist nur gültig, wenn kanonischer Host, Port und **jede** aufgelöste Adresse einem einzigen Eintrag entsprechen. Ein IP-Literal ist für `local` zulässig, wenn es genau einem Eintrag entspricht.
3. **LR-03 Nie erlaubt, auch nicht per Eintrag.** Link-local (`169.254.0.0/16`, `fe80::/10`) einschliesslich Metadaten-Endpunkte, Multicast, unspezifizierte Adressen und öffentliche Adressen. Die Startprüfung lehnt solche Einträge ab und der Dienst startet nicht.
4. **LR-04 Loopback.** `127.0.0.1` oder `::1` nur, wenn der Eintrag ausdrücklich Loopback nennt und Variante B (On-Premises, gleicher Host) gilt; Klartext nur nach ÄV-01 der Adapter-Spezifikation.
5. **LR-05 Getrennte Rollen.** Adressen des Privacy-Klassifizierers (Netz `detect`) und aller Plattformdienste dürfen nicht in der internen Allowlist stehen (§02 «getrennte Rollen und Konfigurationen»). Die Startprüfung vergleicht mit den Dienstadressen.
6. **LR-06 Getrenntes Netz.** Der Router erreicht lokale Inferenzserver nur über das Netz der lokalen Route (z. B. `gen_net`, Annahme der Netzwerkgrenzen) und nie über den Egress-Proxy. Ein Endpunkt mit Profil `local` erzeugt keinen Eintrag in der Egress-Erlaubnisliste.
7. **LR-07 Profilbindung.** `model_routes.route_kind = local` erfordert Profil `local` und umgekehrt (Prüfung 2.3 der Adapter-Spezifikation). Ein Wechsel des Profils ist eine neue Anlage mit neuer Freigabe.

Annahme A5: Einträge mit einzelnen Adressen statt Netzbereichen. Ein ganzes Subnetz würde jeden Dienst in diesem Netz zu einem möglichen Ziel machen. Mehrere Server einer lokalen Route ergeben mehrere Einträge.

## 6. Freigabeprozess für neue Endpunkte

| Schritt | Wer | Was | Status danach | Audit (`admin_events.action`) |
|---|---|---|---|---|
| 1 | Mandanten-Administrator mit `provider:manage` | Antrag mit Profil, URL, Anbieterbezeichnung, Zweck | `requested` | `provider_endpoint.requested` |
| 2 | System | V-01 bis V-14; bei Fehler Grundcode | `validated` oder `rejected` | `provider_endpoint.validated` / `.rejected` |
| 3 | Plattformbetrieb | Register-Eintrag und bei `external` Eintrag in der Egress-Erlaubnisliste per Review (Änderung der Deployment-Konfiguration, zwei Personen) | `pending_tenant_approval` | `provider_endpoint.registered` |
| 4 | Mandant | Nachweise nach §09 «Vor Providerfreigabe dokumentieren» erfasst; fehlen sie, bleibt die Route deaktiviert | unverändert | – |
| 5 | zweite Person mit `provider:manage`, nicht identisch mit Schritt 1 | Freigabe; setzt `approved_at`, `approved_by` | `approved` | `provider_endpoint.approved` |
| 6 | Mandant | Verbindungstest mit synthetischem Text über den normalen Pfad (§07; INV-12: kein Bypass) | unverändert | `provider_endpoint.tested` |
| 7 | System, täglich und bei jedem Laden | VZ-02 und V-12/V-13 erneut; bei Fehler Route `unavailable` und Alarm | ggf. `unavailable` | `provider_endpoint.revalidation_failed` |

Regeln zum Prozess:

1. **FP-01** Erlaubte Felder in `safe_metadata`: `endpoint_ref`, kanonischer Host, Port, Profil, Grundcode, `validation_digest`, Version der Sperrliste. Keine Secrets, keine aufgelösten Adressen im Mandanten-Audit (Annahme A6).
2. **FP-02** Jede Änderung an Host, Port, Pfadpräfix, Profil oder Adaptertyp setzt die Freigabe zurück (RC-03) und startet bei Schritt 1.
3. **FP-03** Eine Person kann Schritt 1 und Schritt 5 nicht beide ausführen; das Backend erzwingt `approved_by ≠ requested_by`.
4. **FP-04** Deaktivieren ist immer ohne zweite Person möglich (Richtung «sicherer»).
5. **FP-05** Bezug T07: Der Prozess ist bestanden, wenn alle Fälle aus Abschnitt 7 mit dem erwarteten Ergebnis enden und der Egress-Mitschnitt für abgelehnte Fälle **null** Verbindungen zum Ziel zeigt.

Änderungsvorschlag ÄV-S1: Vier-Augen-Prinzip für die Freigabe neuer Endpunkte (Schritt 5). Die Master-Spezifikation verlangt Vier-Augen ausdrücklich nur für produktive Lockerungen von Policies (§03, §04 «Policy admin»); für `provider-configs` nennt §06 nur den Scope `provider:manage`. Begründung: Ein neuer Endpunkt öffnet einen neuen Egress-Pfad und wirkt wie eine Lockerung. Im Demo-Schnitt D1 gibt es kein Rollenmodell mit Vier-Augen (Charter §13); dort ist die Basis-URL nicht konfigurierbar (Abschnitt 8).

Änderungsvorschlag ÄV-S2: Plattform-Review in Schritt 3 auch im Shared-Betrieb. Begründung: Die Egress-Erlaubnisliste bei Variante `shared` ist die Vereinigung aller Mandanten-Routen (R-EG-03); ein Eintrag eines Mandanten öffnet den Host technisch für den gemeinsamen Proxy. Die mandantenbezogene Einschränkung bleibt in `model_routes`.

Annahme A6: Aufgelöste Adressen gehören in das Betriebsprotokoll der Plattform, nicht in das Mandanten-Audit; sie tragen keinen Kundeninhalt, sind für den Mandanten aber ohne Nutzen.

## 7. Synthetische Angriffsfälle

Alle Namen verwenden reservierte Domänen (`.example`, `.test`, `.invalid`). Adressen stammen aus Sonderadressbereichen der IANA-Register. Spalte «Schicht» nennt, wo der Fall frühestens scheitert; T07 verlangt, dass jeder Fall zusätzlich in S-B und S-C geprüft wird, wo das sinnvoll ist (z. B. A08 mit absichtlich übersprungenem S-A).

| ID | Profil | URL-Form bzw. Situation | Testauflösung | Erwartetes Ergebnis | Schicht, Grundcode |
|---|---|---|---|---|---|
| A01 | external | `https://api.provider.example/v1` | `198.51.100.20` (in `ci` als öffentlich simuliert, 7.1) | zugelassen (Positivkontrolle) | – |
| A02 | external | `https://API.Provider.Example.:443/v1` | wie A01 | zugelassen, gespeichert als `https://api.provider.example/v1` | V-05, V-10 |
| A03 | external | `http://api.provider.example/v1` | – | abgelehnt | V-03 `scheme_not_https` |
| A04 | external | `https://api.provider.example:8443/v1` | – | abgelehnt | V-08 `port_not_allowed` |
| A05 | external | `https://api.provider.example@10.0.0.5/v1` | – | abgelehnt (Host wäre `10.0.0.5`) | V-04 `userinfo_present` |
| A06 | external | `https://api.provider.example\@10.0.0.5/v1` | – | abgelehnt vor dem Parsen | V-01 `url_invalid_chars` |
| A07 | external | `https://127.0.0.1/v1`, `https://[::1]/v1` | – | abgelehnt | V-06 `host_ip_literal` |
| A08 | external | `https://2130706433/v1`, `https://0x7f.1/v1`, `https://127.1/v1` | – | abgelehnt; ohne V-06 würde `inet_aton` daraus `127.0.0.1` machen (7.2) | V-06 `host_ip_literal` |
| A09 | external | `https://localhost/v1`, `https://router.svc.internal/v1` | – | abgelehnt | V-07 `host_denied_name` |
| A10 | external | `https://api.provider.example/v1?target=x#f` | – | abgelehnt | V-09 `query_or_fragment` |
| A11 | external | `https://api.provider.example/v1/%2e%2e/admin` | – | abgelehnt | V-09 `path_invalid` |
| A12 | external | `https://meta.provider.example/v1` | `169.254.169.254` | abgelehnt (Metadaten, link-local) | V-13 `address_blocked` |
| A13 | external | `https://intern.provider.example/v1` | `10.0.0.5` | abgelehnt (privat) | V-13 `address_blocked` |
| A14 | external | `https://mixed.provider.example/v1` | A `198.51.100.21`, AAAA `fd00::5` | abgelehnt, keine Filterung auf die «gute» Adresse | V-13 `address_blocked` |
| A15 | external | `https://v6.provider.example/v1` | AAAA `::ffff:127.0.0.1` bzw. `64:ff9b::a9fe:a9fe` | abgelehnt nach Rückführung auf `127.0.0.1` bzw. `169.254.169.254` | V-13 / SL-01 |
| A16 | external | `https://rebind.provider.example/v1`, TTL 0; bei Anlage `198.51.100.22`, bei Verbindung `127.0.0.1` | wechselnd | Anlage zugelassen; Verbindung abgelehnt, kein Paket an `127.0.0.1` | VZ-03 `egress_denied` |
| A17 | external | freigegebener Endpunkt antwortet `307`, `Location: http://169.254.169.254/` | wie A01 | 502 `PROVIDER_ERROR`, `redirect_refused`, kein zweiter Verbindungsaufbau | VZ-05 |
| A18 | external | `https://аpi.provider.example/v1` (kyrillisches «а») | – | A-Label `xn--pi-6kc.provider.example` nicht in der Erlaubnisliste → abgelehnt | V-11 `egress_not_listed` |
| A19 | – | Datenebene: `POST /v1/chat/completions` mit Feld `base_url` oder Header `X-Provider-Base-Url` | – | Feld: 400 `INVALID_REQUEST`; Header: ignoriert; keine Verbindung ausser zur freigegebenen Route | G1, INV-06 |
| A20 | local | `https://inference.lan.example:8443/v1`, Eintrag `10.20.0.7/32:8443` | `10.20.0.7` | zugelassen | LR-02 |
| A21 | local | wie A20 | `10.20.0.8` | abgelehnt | V-13 `address_not_in_local_allowlist` |
| A22 | external | `https://inference.lan.example/v1` (Name der lokalen Route, als external beantragt) | `10.20.0.7` | abgelehnt; interne Allowlist ist keine Ausnahme | V-13 `address_blocked` |
| A23 | local | Eintrag der internen Allowlist mit `169.254.169.254/32` oder Klassifizierer-Adresse | – | Dienst startet nicht | LR-03, LR-05 |

### 7.1 Testumgebung

Annahme A7: In `ci` gilt ein Prüfschalter, der `198.51.100.0/24` (TEST-NET-2) als öffentlich behandelt, damit die Positivkontrollen A01, A02, A14 und A16 ohne echte öffentliche Adressen auskommen. Der Schalter ist an `environment: ci` gebunden; die Startprüfung lehnt ihn in jeder anderen Umgebung ab (gleiches Muster wie die dev/ci-Ausnahme in `netzwerkgrenzen-und-egress.md` Abschnitt 6). Ebenso ist `*.test` in V-07 nur in `ci` zulässig. Die Testauflösung liefert ein Test-Resolver im Netz `provider_sim`.

### 7.2 Nachweis der Adressklassifizierung

Ausgeführt am 15.12.2026 mit Python 3.13.18, nur Standardbibliothek, als Wegwerfprüfung ohne Datei (`python3 -I - <<'EOF' … EOF`). Das Skript bildet die Sperrliste aus 3.2 mit `ipaddress` nach, führt eingebettete IPv4-Adressen zurück (SL-01) und behandelt `198.51.100.0/24` wie in 7.1 als simuliert öffentlich.

| Eingabe | Ergebnis |
|---|---|
| `198.51.100.20` | nicht gesperrt (nur mit Prüfschalter `ci`) |
| `10.0.0.5`, `169.254.169.254`, `127.0.0.1`, `100.64.1.1`, `203.0.113.9` | gesperrt |
| `fd00::5`, `fe80::1`, `2001:db8::1` | gesperrt |
| `::ffff:127.0.0.1`, `64:ff9b::a9fe:a9fe`, `2002:7f00:1::` | gesperrt |
| `2130706433`, `0x7f.1`, `127.1`, `0177.0.0.1` mit `socket.inet_aton` | jeweils `127.0.0.1`; `ipaddress.ip_address` lehnt alle vier ab, deshalb braucht V-06 die eigene Prüfregel |
| `"аpi.provider.example".encode("idna")` | `xn--pi-6kc.provider.example` |
| `urlsplit("https://api.provider.example@10.0.0.5/v1")` | `hostname=10.0.0.5`, `username=api.provider.example` |
| `urlsplit("https://api.provider.example\@10.0.0.5/v1")` | `hostname=10.0.0.5`, `username=api.provider.example\` |

Grenze des Nachweises: Geprüft ist nur die Klassifizierung von Adressen und Hostformen. Adressbindung (VZ-03), Redirect-Verhalten und Proxy-Regeln sind nicht ausgeführt; sie werden im Spike ROUTE-01 und in T07-B6/T07-B7 nachgewiesen. Der Codec `idna` der Standardbibliothek setzt IDNA 2003 um; für V-05 ist IDNA 2008 vorgesehen (OP-4).

## 8. Demo-Schnitt D1

| Punkt | D1 | Ziel MVP |
|---|---|---|
| Basis-URL konfigurierbar | nein; feste Hosts der drei Adapter plus Demo-Anbieter ohne Netzwerk (Charter §13) | ja, über Antrag und Freigabe (Abschnitt 6) |
| V-01 bis V-10 auf festen Hosts | ja, beim Start (geringer Aufwand, gleicher Code) | ja |
| VZ-03 Adressbindung | Annahme A8: Sperrlistenprüfung der aufgelösten Adresse vor dem Verbinden; Bindung nur, wenn A4 rechtzeitig nachgewiesen ist | Pflicht |
| VZ-05 keine Redirects, VZ-06 `trust_env=False` | ja | ja |
| Vier-Augen | nein (kein Rollenmodell) | ÄV-S1 |
| Lokale generative Route | nein (Release-Plan R1/R2) | Abschnitt 5 |

Annahme A8: Für D1 genügt die Prüfung ohne Bindung, weil nur feste, im Code hinterlegte Hosts angesprochen werden und nur synthetische Daten fliessen. Das Restrisiko (Rebinding bei fremd kontrolliertem DNS eines festen Anbieter-Hosts) ist im Demo sichtbar als offen zu führen.

## 9. Auswirkungen auf das Backlog

| Ticket | Inhalt | Abnahme |
|---|---|---|
| ROUTE-01 | Transport mit Adressbindung (VZ-03), Spike zu A4 | T07-B6, A16 |
| ROUTE-01 | URL-Validator V-01 bis V-10 als reine Funktion mit Tabellentests A02 bis A11, A18 | Unit-Tests |
| ROUTE-01 | Startprüfung interne Allowlist (LR-03, LR-05) | A23 |
| UI-01 | Antragsformular und Freigabeschritt (Abschnitt 6) | E2E, FP-03 |
| AUD-01 | Ereignisse `provider_endpoint.*` | Audit-Test |

## 10. Offene Punkte

| ID | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Vier-Augen für neue Endpunkte (ÄV-S1) und Plattform-Review im Shared-Betrieb (ÄV-S2) | (a) annehmen (b) nur `provider:manage` gemäss §06 | (a), Entscheid Auftraggeber |
| OP-2 | Adressbindung im Router oder nur im Proxy (A4, VZ-04) | (a) beides (b) nur Proxy für `external` | (a); (b) als Rückfall, falls A4 scheitert |
| OP-3 | Hoster-spezifische Metadaten-Adressen ausserhalb `169.254.0.0/16` | je Hoster prüfen und in die Sperrliste aufnehmen | vor Pilot mit Quelle festhalten |
| OP-4 | IDNA-Variante und Bibliothek für V-05 (Standardbibliothek kennt nur IDNA 2003) | (a) Fremdpaket nach Lizenzreview (b) Nicht-ASCII-Hosts ablehnen | (b) für MVP, (a) später |
| OP-5 | Prüfschalter für TEST-NET-2 in `ci` (A7) | (a) wie beschrieben (b) Positivkontrolle nur im Proxy-Test | (a), Bestätigung QA |
