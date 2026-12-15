# ADR-007: Schlüsselmanagement für Anbieter-Schlüssel, Gateway-API-Schlüssel und Pepper

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 «Stack-Vorschlag», «Trust Boundaries», «ADRs (vor Build)», §04 «Auth und Schlüssel», «Secret Exposure», «Incident Response», §05 `api_keys`, `provider_configs.secret_ref`, Retention, §06 Control Plane, §08 Varianten, Baseline, Release Gate, §10 T06, T08, T12, T15; INV-27, INV-28, INV-29; GAP-INF-08; Charter §13 Demo-Schnitt D1

## Status

| Feld | Wert |
|---|---|
| Status | **Vorgeschlagen - Entscheid des Inhabers ausstehend** für die Wahl des konkreten KMS- bzw. Secret-Store-Anbieters (E3, hängt am Hosting-Entscheid ADR-004). Alle übrigen Teilentscheide E1, E2, E4 bis E14: **Angenommen (Team), vorbehaltlich Freigabe am Phasentor** |
| Datum des Entscheids | Team: Dezember 2026 (Feinkonzept-Welle vor Gate 1); Inhaber: offen |
| Ticket | ARCH-01; Umsetzung IAM-01, ROUTE-01, DB-01, OPS-01, D1-01, D1-09, D1-10 |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-004 (Hosting, KMS am Standort), ADR-005 (DB-Rollen, `authn`-Funktionen), ADR-006 (Signaturschlüssel der Checkpoints), ADR-008 (On-Prem ohne externen Dienst), ADR-001 (Prozessrollen), Kandidat E-03 (Egress-Architektur) |

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | Security Engineer (gemäss ADR-Index); verfasst durch Chefarchitekt |
| Beteiligte Fachrollen | DevOps/Platform Engineer, Datenbank-Architekt, Privacy Engineer, QA/Test Engineer |
| Annahme durch | Chefarchitekt/PO für die Teilentscheide; Owner LeLu KLG für den KMS-Anbieter zusammen mit ADR-004 |

## Kontext

Zu entscheiden ist, wie Gateway AI drei Geheimnisklassen erzeugt, speichert, rotiert und widerruft: Anbieter-Schlüssel der Kunden (BYOK), Gateway-API-Schlüssel und den Pepper für deren HMAC-Digest. Die Entscheidung muss vor IAM-01 und ROUTE-01 fallen und gleichzeitig den Demo-Schnitt D1 (Charter §13) tragen.

Vorhandene Konzepte, auf die dieser ADR aufbaut (nicht wiederholt):

| Dokument | Festlegungen | Hier offen gelassen |
|---|---|---|
| `docs/design/platform/auth/api-schluessel-format-und-speicherung.md` | Format, Prüfsumme, HMAC-Regeln H1 bis H4, Pepper PE1 bis PE6, Rotation RO1 bis RO7, Prüfablauf P01 bis P14, Geheimhaltung G1 bis G7, Tests AK-T01 bis AK-T25 | OP-AK-02 (HMAC in App oder KMS), OP-AK-03 (Frist) |
| `docs/design/providers/anbieter-schluesselverwaltung.md` | Umschlagverschlüsselung (DEK/KEK, AAD), Regeln S-01 bis S-12, Lebenszyklus, Prüffälle PK-01 bis PK-07 | O-2 (KEK je Mandant), O-3 (Zwischenspeicher), O-4 (Lesepfad), ÄV-4 (INV-28) |
| `docs/infrastructure/infrastrukturplanung.md` 9.1 bis 9.3 | Secret-Klassen S-A bis S-D, Optionen K1 bis K4, Rotationsintervalle | Entscheid K1/K2/K3 «in ADR-007», GAP-INF-08 |
| `docs/design/platform/ops/bereitstellungsvarianten.md` | `START_SECRET_BACKEND` je Variante, RG-07 | – |

Randbedingungen: Master v0.2 §04 verlangt die Anforderungen R-01 bis R-12 (Abschnitt «Abdeckung der Anforderungen»). Der Hosting-Anbieter ist nicht gewählt (Master v0.2 «Entscheidungen, die der Auftraggeber noch bestätigen muss»). Variante B muss offline laufen (§08, T15). D1 läuft als ein Prozess mit SQLite und nur synthetischen Daten.

ANNAHME A-1: Das Team ist sehr klein; jeder zusätzliche kritische Dienst (Unseal, HA, Upgrades) zählt als erheblicher Betriebsaufwand.
ANNAHME A-2: Anbieter-Schlüssel werden nur über die Control Plane oder (in D1) über die Oberfläche bzw. eine Konfigurationsdatei eingegeben; es gibt keinen Import aus Kundensystemen.

### Schlüsselinventar

| Nr. | Schlüssel | Zweck | Erzeugung | Persistiert als | Zugriff zur Laufzeit |
|---|---|---|---|---|---|
| K-API | Gateway-API-Schlüssel | Authentisierung von Servicekonten | Server, CSPRNG, Zufallsteil 256.03 Bit | nur Schlüssel-ID (`prefix`), `digest`, `pepper_version` | Klartext nur bei Erstellung (einmal) und je Anfrage im Speicher |
| K-PEP | Pepper | HMAC-Schlüssel für `digest` | 32 Byte CSPRNG, je Version | Secret Store bzw. Datei, nie DB | Prozessrolle mit Schlüsselprüfung, nur lesend |
| K-PRV | Anbieter-Schlüssel (BYOK) | Authentisierung beim KI-Anbieter | durch den Kunden beim Anbieter | Chiffrat plus eingepackter DEK | nur Provider-Schicht, nach dem Egress-Gate |
| K-DEK | Datenschlüssel | verschlüsselt genau eine K-PRV-Version | 32 Byte CSPRNG | nur eingepackt (`wrapped_dek`) | nur während eines Aufrufs |
| K-KEK | Hauptschlüssel | packt DEK ein und aus | im KMS bzw. beim Kunden | nie ausserhalb KMS bzw. Hauptschlüsseldatei | Einpacken: `control`; Auspacken: nur Provider-Schicht |
| K-SIG | Signaturschlüssel Audit-Checkpoints | ADR-006 Entscheid Nr. 12 | asymmetrisch, je Version | KMS-Schlüssel oder Secret Store | nur Versiegelungsjob (`jobs`) |
| K-ACT | Akteur-Schlüssel | `actor_ref` (Datenmodell Abschnitt 9) | 32 Byte je Mandant und Version | Secret Store, DB nur Referenz und Version | Gateway-Prozessrollen |
| K-PLT | Plattform-Geheimnisse | DB-Rollen (ADR-005), Session/CSRF, Backup | gemäss `infrastrukturplanung.md` 9.1 (S-B, S-C) | Secret Store bzw. KMS | Dateien in tmpfs |

LeLu-Schlüssel (Anbieterzugang aus dem Vertrag der LeLu) folgen technisch K-PRV über den Plattformweg; sie sind nicht in D1.

## Entscheidungstreiber

1. Sicherheitsinvarianten aus Master v0.2 §04 vollständig und einzeln erfüllt (R-01 bis R-12).
2. Fail closed: Fehlt ein Schlüssel oder ein Dienst, gibt es keinen Egress und keine Annahme ungeprüfter Schlüssel.
3. Least Privilege: Einpacken und Auspacken getrennt; nur die Provider-Schicht kann Anbieter-Schlüssel entschlüsseln.
4. Offline-Fähigkeit für Variante B ohne externen Dienst (T15).
5. Betreibbarkeit durch ein sehr kleines Team: Rotation, Sicherung und Verlust beherrschbar.
6. Latenz und Verfügbarkeit im Anfragepfad.
7. Umsetzbarkeit des Demos D1 bis 15.12.2026 abends ohne Zusatzdienst.
8. Umkehrbarkeit: Backend austauschbar ohne Änderung im Kern.

## Optionen

### Option A: Hauptschlüssel aus Umgebungsvariable oder Datei, Umschlagverschlüsselung in der DB (K3a)

Ein 256-Bit-Hauptschlüssel wird beim Start aus einer Datei (oder Umgebungsvariable) gelesen. Anbieter-Schlüssel liegen als AES-256-GCM-Chiffrat mit eingepacktem DEK in `provider_secret_versions`; Pepper als eigene Datei. Kein Zusatzdienst, offline. Ein- und Auspacken geschehen im Prozess, der den Hauptschlüssel hat; Rechtetrennung gibt es nur über Prozess- und Dateirechte, ein externes Protokoll der Entschlüsselungen fehlt.

### Option B: Externer Secret Store, Vault-kompatibel (K2)

Ein Vault-kompatibler Dienst, zum Beispiel OpenBao. B1: Anbieter-Schlüssel im KV-Speicher, DB hält nur den Pfad. B2: Transit als KEK, Chiffrat in der DB. Transit bietet laut Dokumentation Verschlüsselung als Dienst, Schlüsselversionen, Rewrap ohne Offenlegung des Klartexts sowie HMAC und Signatur [Q1]. Eigener kritischer Dienst mit Unseal, Hochverfügbarkeit, Backup und Upgrades.

### Option C: Cloud-KMS des Hosters (K1), Variante Secret Manager eines Hyperscalers (K4)

KEK im KMS des Hosters am freigegebenen Standort; Umschlagverschlüsselung wie A, aber Ein- und Auspacken über KMS-Aufrufe mit getrennten Rechten je Workload und Verschlüsselungskontext als AAD. Bei AWS KMS ist der Kontext als AAD an das Chiffrat gebunden [Q2]; ob das KMS des gewählten Hosters dasselbe bietet, ist UNVERIFIZIERT. Der in `infrastrukturplanung.md` 7 geführte Schweizer Kandidat hat ein KMS als Produkt angekündigt [Q6]; Funktionsumfang UNVERIFIZIERT. K4 nur, falls ADR-004 einen Hyperscaler wählt.

### Option D: On-Prem ohne Cloud-Dienst

D1 entspricht Option A mit einem Hauptschlüssel in Verwahrung des Kunden (Datei, Rechte 0400, tmpfs). D2: hardwaregebundener Hauptschlüssel (TPM, HSM). D3: vorhandener Vault-Dienst des Kunden (Option B). Paketierung, Installation und Offline-Betrieb regelt ADR-008 (`docs/adr/ADR-008-offline-deployment.md`, vorgesehen).

### Option E: Nur Konfiguration und Prozessspeicher, keine Persistenz von Anbieter-Schlüsseln

Anbieter-Schlüssel kommen aus einer Secret-Datei der Konfiguration oder werden über die Oberfläche eingegeben und nur im Arbeitsspeicher gehalten; nach Neustart ist ein über die Oberfläche eingegebener Schlüssel weg. Keine Kryptobibliothek, keine Tabelle. Für Mandantenbetrieb und Rotation mit Historie ungeeignet.

### Teilfrage Pepper: HMAC in der Anwendung oder im KMS

P-a: Pepper je Version beim Start in den Speicher laden, HMAC lokal (`hmac.digest`). P-b: HMAC je Anfrage im KMS oder Transit mit nicht exportierbarem Schlüssel (AWS KMS bietet HMAC-Schlüssel, die das KMS nicht unverschlüsselt verlassen, ohne automatische Rotation, Quelle übernommen aus `api-schluessel-format-und-speicherung.md` [Q5]).

## Trade-offs

| Kriterium | A (lokal, DB) | B (Vault-kompatibel) | C (KMS des Hosters) | D (On-Prem) | E (nur Speicher) |
|---|---|---|---|---|---|
| Sicherheit und Invarianten | mittel: Hauptschlüssel auf demselben Host wie App und DB, keine Trennung Ein-/Auspacken | gut: Rechte je Pfad, Protokoll | gut: KEK nicht exportierbar, Rechte je Workload, Protokoll (je Anbieter UNVERIFIZIERT) | D1 mittel, D2 gut, D3 gut | gut für Persistenz (nichts gespeichert), schwach für Betrieb |
| Datenschutz | Chiffrat in Backups, Krypto-Löschung nur über Hauptschlüssel | Krypto-Löschung über Transit-Schlüssel | Krypto-Löschung über KEK je Kunde | Kunde verwahrt selbst | nichts zu löschen |
| Aufwand und Komplexität | gering | hoch | gering bis mittel | D1 gering, D2 hoch | sehr gering |
| Betrieb SaaS | Hauptschlüssel-Rotation manuell | eigener kritischer Dienst | verwalteter Dienst, pro Auspacken ein Aufruf | – | ungeeignet (Neustart verliert Schlüssel) |
| Betrieb On-Prem | geeignet | nur wenn Kunde es betreibt | nicht offline | geeignet | ungeeignet |
| Verfügbarkeit im Anfragepfad | lokal | Dienst im Pfad | KMS im Pfad (fail closed) | lokal | lokal |
| Umkehrbarkeit | hoch hinter Port | hoch hinter Port | hoch hinter Port | hoch hinter Port | Wechsel zu A/C trivial |
| Pepper P-a / P-b | P-a | P-a, P-b möglich | P-a, P-b möglich | P-a, P-b mit HSM | P-a |

P-a gegen P-b: P-b schützt den Pepper auch bei Kompromittierung des Hosts, kostet aber je Anfrage einen Netzaufruf (Latenz, Kosten, Verfügbarkeit) und macht das KMS zur Bedingung jeder Authentisierung. Bei 256 Bit Zufall bringt der Pepper nur Zusatzschutz gegen Prüfen gefundener Schlüssel an einem DB-Abzug (`api-schluessel-format-und-speicherung.md` 3.2). Der Gewinn rechtfertigt die Abhängigkeit im MVP nicht.

## Entscheid

1. **E1 Ein Port, mehrere Backends.** `SecretPort` (Anbieter-Schlüssel ein- und auspacken) und `PepperRing` (Pepper-Versionen laden) mit den Backends `kms` (C), `transit` (B2), `local-envelope` (A/D1) und `memory` (E). Auswahl über `START_SECRET_BACKEND`. `memory` startet nur mit Umgebungskennung `demo`; sonst verweigert der Start.
2. **E2 Gateway-API-Schlüssel** nach `api-schluessel-format-und-speicherung.md` ohne Abweichung: Zufallsteil 43 Zeichen Base62 (256.03 Bit), Anzeigeform `gwk_<env>_<schlüssel-id>…`, persistiert nur Schlüssel-ID, `digest` (HMAC-SHA-256 über den ganzen Schlüssel) und `pepper_version`; Vergleich nur mit `hmac.compare_digest`; Platzhalter-Vergleich bei unbekannter ID; Ablauf Pflicht, höchstens 365 Tage; kein Prüf-Zwischenspeicher. Kein langsames Passwort-Hashverfahren (H3).
3. **E3 SaaS (Variante A): Option C.** Konkreter KMS-Anbieter = Entscheid des Inhabers mit ADR-004. Pflichtkriterien für die Wahl (je Anbieter vor Entscheid zu prüfen, heute UNVERIFIZIERT): (a) Standort in freigegebener Region, (b) Kontext bzw. AAD beim Ein- und Auspacken, (c) getrennte Rechte für Einpacken und Auspacken je Workload-Identität, (d) Schlüsselversionen mit Rewrap, alte Versionen bleiben entschlüsselbar, (e) Protokoll der Schlüsselaufrufe, (f) nicht exportierbarer KEK, (g) Löschschutz mit Wartefrist, (h) IaC-Unterstützung. Erfüllt kein Kandidat (b) bis (e): Rückfall auf B2 (Transit selbst betrieben), nicht auf A.
4. **E4 Anbieter-Schlüssel** nach `anbieter-schluesselverwaltung.md` 3 bis 6: AES-256-GCM, DEK je Version, AAD v1 aus serverseitigem Kontext, Tabelle `provider_secret_versions` (ÄV-2 angenommen), höchstens eine Version `active`. **Write-only:** Nach der Hinterlegung ist ein Anbieter-Schlüssel nie wieder anzeigbar, auch nicht teilweise (S-01, INV-29); die Oberfläche zeigt nur Status, Version und Zeitpunkte. KEK je Umgebung im Pilot, KEK je Kunde bei dediziertem Stack und On-Prem (O-2 a). AES-GCM aus einer geprüften Bibliothek; Kandidat `cryptography` (Lizenz Apache-2.0 OR BSD-3-Clause [Q4]), Version über die Basisversionen-Festlegung.
5. **E5 Kein Zwischenspeicher** für entschlüsselte Anbieter-Schlüssel im MVP (S-08, O-3 a). Wiedereröffnung nur bei gemessener KMS-Latenz oder -Verfügbarkeit, dann mit sofortiger Leerung bei Widerruf und Test PK-05.
6. **E6 Auspacken nur in der Provider-Schicht.** Rechte: Prozessrolle `control` darf einpacken, nicht auspacken; nur die Identität der Provider-Schicht darf auspacken. Lesepfad (O-4): Empfehlung Variante (b) aus `infrastrukturplanung.md` 9.2 (Gateway übergibt das eingepackte Chiffrat, der Router packt aus); endgültig mit E-03. Beide Varianten erfüllen diesen ADR.
7. **E7 Pepper: P-a.** 32 Byte (PE1), je Version ein Eintrag (`gateway/<env>/api-key-pepper/v<n>`), zur Laufzeit als Datei in tmpfs eingebunden (Klasse S-B), nie in DB, DB-Backup, Image, Repository (auch nicht verschlüsselt im Betriebs-Repo), CI-Variablen oder Umgebungsvariablen. Start lädt alle aktiven Versionen und `current_pepper_version`; fehlt eine, ist nicht 32 Byte lang oder ist die Datei für andere lesbar: nicht bereit, keine Schlüsselprüfung (PE3). P-b nur auf Kundenwunsch bei On-Prem mit HSM, dann eigener ADR.
8. **E8 Pepper-Rotation mit Version je Digest** nach RO1 bis RO7: neue Version anlegen und als aktuell setzen, alte bleibt geladen; bei erfolgreicher Prüfung mit alter Version Digest neu berechnen und per Vergleich-und-Tausch zurückschreiben (`authn.rehash_api_key`, ÄV-AK-01); alte Version entfernen, wenn kein gültiger Schlüssel sie nutzt, spätestens nach 365 Tagen. Takt: jährlich und bei Verdacht. Erzwungene Umstellung mit Frist 30 Tage (OP-AK-03); danach sind ungenutzte Schlüssel ungültig (401, `pepper_retired`) und werden neu ausgestellt.
9. **E9 Sicherung und Verlust des Peppers.** Sicherung getrennt vom DB-Backup in eigener Verwahrung (Vorschlag: KMS-verschlüsselte Kopie in einem zweiten Verwaltungsbereich plus versiegelte Offline-Hinterlegung mit Vier-Augen-Zugriff). Restore der DB ohne passenden Pepper macht alle API-Schlüssel ungültig, aber keine anderen Daten unbrauchbar (Szenarien unten).
10. **E10 Widerruf sofort.** API-Schlüssel: `revoked_at`, wirksam ab der nächsten Anfrage (P14). Anbieter-Schlüssel: Version `revoked`, Konfiguration `disabled`, kein automatischer Ersatz; beim Anbieter widerruft der Besitzer. Restore wendet Widerrufe aus dem Sperr- und Löschjournal erneut an, bevor die externe Route öffnet (GAP-DATA-08).
11. **E11 Keine Pass-through-Authorization.** Fremde Präfixe werden vor jedem Lookup abgewiesen (P04); der Client-`Authorization`-Header und Anbieter-Header des Clients erreichen nie einen Anbieter (S-05); ein Schlüssel im Prompt ist Inhalt der Klasse SECRET (S-06).
12. **E12 Keine Geheimnisse in Logs und Images:** G1 bis G7, S-02, S-03; `repr` ohne Inhalt; `Authorization` auf der Sperrliste der Instrumentierung; Secret-Scan in CI und Image-Scan blockieren den Merge bzw. das Release.
13. **E13 Weitere Schlüssel (Verträglichkeit).** K-SIG: asymmetrisches Verfahren (zum Beispiel Ed25519, UNVERIFIZIERT (Modellwissen) zur Verfügbarkeit im gewählten KMS), Signatur im KMS, sonst privater Schlüssel als Datei in tmpfs nur für `jobs`; alte öffentliche Schlüssel bleiben für die Audit-Aufbewahrung prüfbar (ADR-006 OP 1 a). K-ACT: Ablage wie Pepper, je Mandant und Version; das Verfahren (a) oder (d) aus Datenmodell Abschnitt 9 entscheidet dieser ADR nicht (Offener Punkt 4). K-PLT: nach `infrastrukturplanung.md` 9.1 und 9.3.
14. **E14 On-Prem (Variante B): Option D1** (`local-envelope`) als Standard, Hauptschlüssel und Pepper-Dateien vom Installer erzeugt und beim Kunden verwahrt; D3 auf Wunsch; D2 später. Die Umsetzung (Installer, Offline-Bundle, T15) übernimmt ADR-008.

### Demo D1 und MVP-Zielbild

| Gegenstand | Demo D1 (Charter §13) | MVP-Zielbild |
|---|---|---|
| Gateway-API-Schlüssel | wie MVP, Umgebungskennung `demo`; Erstellen mit einmaliger Anzeige, Widerruf | E2, Umgebung `live`/`test` |
| Ablage API-Schlüssel | SQLite `api_keys`: `prefix`, `digest`, `pepper_version = 1`, `expires_at`, `revoked_at` | PostgreSQL mit RLS, `authn`-Funktionen (ADR-005) |
| Pepper-Quelle | Datei `api_key_pepper_v1` (64 Hex-Zeichen, Rechte 0600) aus dem Secret-Verzeichnis, als Compose-Secret unter `/run/secrets/` eingebunden [Q3]; Startskript erzeugt sie einmalig vor dem ersten Start ausserhalb von Repository und Datenvolumen, überschreibt nie; das Gateway selbst erzeugt keinen Pepper und startet ohne ihn nicht | Secret Store bzw. KMS, Datei in tmpfs (E7) |
| Pepper-Rotation | nicht vorgeführt; Spalte und Ring-Struktur identisch zum MVP | E8, Runbook, T12 |
| Anbieter-Schlüssel | Option E: nur des Kunden (BYOK). Quelle 1: Secret-Datei, deren Name `provider_configs.secret_ref` nennt. Quelle 2: Eingabe in der Oberfläche, write-only, nur im Prozessspeicher; Hinweis in der Oberfläche, dass der Schlüssel nach einem Neustart neu einzugeben ist | E4: Umschlagverschlüsselung, KMS (E3) |
| Anbieter-Schlüssel in SQLite | nie, auch nicht verschlüsselt; keine Spalte dafür | nur Chiffrat und `wrapped_dek` |
| Umgebungsvariablen | nicht für Pepper oder Anbieter-Schlüssel | nicht für Geheimnisse (`infrastrukturplanung.md` 9.1) |
| Demo-Anbieter | ohne Schlüssel (`secret_ref` NULL) | entfällt |
| Widerruf | API-Schlüssel sofort; Anbieter-Schlüssel durch Entfernen aus dem Speicher bzw. der Datei | E10 |
| Weitere Geheimnisse | Admin-Passwort, Session-Schlüssel, Akteur-Schlüssel ebenfalls als Secret-Dateien | K-PLT, K-ACT im Secret Store |
| Backup | keines | DB-Backup KMS-verschlüsselt, Pepper getrennt (E9) |

Begründung für Option E in D1: Die Python-Standardbibliothek enthält keine AEAD-Chiffre (UNVERIFIZIERT (Modellwissen), übereinstimmend mit `anbieter-schluesselverwaltung.md` 7); eine Hauptschlüsseldatei neben der SQLite-Datei auf demselben Rechner brächte kaum Schutz, aber eine zusätzliche Abhängigkeit und Fehlerquelle am Vorabend der Vorführung. Option E hält die stärkere Eigenschaft «nie in der Datenbank» ein.

### Verlust- und Kompromittierungsszenarien

| Szenario | Wirkung | Reaktion |
|---|---|---|
| Pepper verloren, keine Sicherung | alle API-Schlüssel ungültig; Inhalte nicht betroffen (keine gespeichert) | neue Pepper-Version, alle Schlüssel neu ausstellen, Kunden informieren |
| Pepper abgeflossen, DB nicht | kein direkter Zugang, Schlüssel nicht ableitbar | erzwungene Rotation (E8, 30 Tage) |
| Pepper und DB-Abzug abgeflossen | gefundene Schlüssel offline prüfbar, nicht berechenbar (256 Bit) | erzwungene Rotation, Schlüssel mit Verdacht widerrufen |
| KEK gelöscht oder Hauptschlüsseldatei verloren | alle Anbieter-Schlüssel unbrauchbar, externe Routen gesperrt (fail closed) | Kunden hinterlegen neu; deshalb Löschschutz (E3 g) bzw. Sicherung der Datei beim Kunden |
| KMS nicht erreichbar | externe Routen 502 `PROVIDER_ERROR`, Vorschau und lokale Route laufen | Alarm, kein Ausweichen (S-07) |
| Anbieter-Schlüssel abgeflossen | Missbrauch beim Anbieter möglich | Widerruf im Gateway und beim Anbieter, Runbook «Schlüssel rotieren», Incident-Prozess §04 |

## Abdeckung der Anforderungen

| Nr. | Anforderung (Master v0.2 §04, sofern nicht anders genannt) | Umsetzung | Nachweis |
|---|---|---|---|
| R-01 | API-Schlüssel zufällig, mindestens 256 Bit | E2, 43 Zeichen Base62, einzeln per `secrets` gezogen | Prüflauf unten, AK-T24 |
| R-02 | einmal anzeigen | E2, G6 | AK-T19 |
| R-03 | nur Präfix und HMAC-Digest persistieren | E2; D1 identisch | Schema-Test D1-09, AK-T20 |
| R-04 | Pepper geschützt gehalten, getrennt von der DB | E7, E9; D1 Secret-Datei ausserhalb Datenvolumen | AK-T23, PEP-02 |
| R-05 | konstantzeitlicher Vergleich | `hmac.compare_digest`, Platzhalter-Vergleich | AK-T22 |
| R-06 | Rotation (Schlüssel, Pepper, Anbieter-Schlüssel, KEK) | E8, E4 Lebenszyklus, KEK-Rewrap | T12 Ü3, PEP-01, PK-07 |
| R-07 | sofortiger Widerruf | E10, P14, E5 | AK-T12, PK-05 |
| R-08 | KMS-gestützte Verschlüsselung von Provider-Secrets und Backups, Least Privilege | E3, E4, E6, E9 | PK-01, PK-06 |
| R-09 | keine Pass-through-Authorization | E11 | AK-T07, PK-03 |
| R-10 | keine Secrets in Logs und Images (Secret Exposure) | E12 | AK-T20, PK-04, Secret-Scan |
| R-11 | kurzlebige Credentials (Secret Exposure) | nur teilweise: KMS-Zugriff über kurzlebige Workload-Identität, soweit der Hoster sie bietet (UNVERIFIZIERT); BYOK-Anbieter-Schlüssel sind langlebig, Ausgleich durch Rotation und Widerruf | Widerspruch W6 |
| R-12 | Secret write-only (§06), keine Secret-Anzeige (§07) | E4, INV-29 | T-SEC-17 |

## Validierung

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| Prüflauf Pepper-Ring (unten) | Verifikation, Rehash, Ausmusterung, Dateirechte wie erwartet | Chefarchitekt | ARCH-01 | erfüllt am 15.12.2026 (Wegwerfskript) |
| AK-T01 bis AK-T25, PK-01 bis PK-07 | alle grün | QA/Test Engineer | IAM-01, ROUTE-01 | offen |
| PEP-01 Rotation | Schlüssel mit Version n funktioniert nach Umschalten auf n+1, danach Version n+1 im Datensatz | QA/Test Engineer | IAM-01, T12 | offen |
| PEP-02 Pepper fehlt, 31 Byte, Rechte 0644 | nicht bereit, keine Prüfung, kein Provideraufruf | QA/Test Engineer | IAM-01, D1-01 | offen |
| PEP-03 Restore mit älterem Pepper-Stand | betroffene Schlüssel 401, keine anderen Daten betroffen | DevOps/Platform Engineer | OPS-01, T12 | offen |
| PEP-04 KEK-Rewrap | alle `wrapped_dek` mit neuer KEK-Version, Chiffrat unverändert, Anfragen ohne Unterbruch | DevOps/Platform Engineer | OPS-01 | offen |
| D1-K-01 | nach Eingabe eines Kanarien-Anbieter-Schlüssels in der Oberfläche: kein Treffer in SQLite-Datei, Logs, Antworten; nach Neustart Status «fehlt» | QA/Test Engineer | D1-09, D1-12 | offen |
| KMS-Kriterien E3 (a) bis (h) | je Kandidat mit Quelle belegt | DevOps/Platform Engineer | ADR-004 | offen |

Widerlegung und Neubeurteilung: Zeigt die Messung, dass ein KMS-Aufruf je externer Anfrage die Latenzziele (§08) oder die Verfügbarkeit gefährdet, wird E5 neu beurteilt. Bietet kein Hosting-Kandidat (b) bis (e), gilt der Rückfall nach E3.

Prüflauf (Wegwerfskript im privaten Arbeitsbereich, nicht im Repository; Python 3.13.18, nur Standardbibliothek, synthetischer 67-Zeichen-Wert ohne Schlüsselgrammatik). Befehl `python3 -I pepper_ring_check.py`, Ausgabe:

```
overwrite of existing pepper refused: True
v1 verify: True | wrong token: False
after rehash+retire v1: True | row version: 2
unused key with retired v1: False
digest differs per pepper version: True
world-readable pepper rejected: pepper_mode
entropy 43 base62 chars: 256.03 bit; 32-byte pepper: 256 bit
```

## Konsequenzen

**Positiv:** Ein Port deckt SaaS, On-Prem und Demo ab; Pepper-Rotation ohne Neuausgabe aktiv genutzter Schlüssel; Anbieter-Schlüssel sind nie wieder lesbar; die AAD bindet Chiffrate kryptografisch an Mandant und Konfiguration.

**Negativ und Restrisiken:** Jeder externe Aufruf hängt am KMS (fail closed, RISK-SEC-05). Im Profil `all-in-one` und solange E-03 offen ist, liegen Auspackrecht und Rohtext im selben Prozess `data` (ADR-001); die Trennung zur Privacy Engine ist dann eine Modulgrenze, keine Sicherheitsgrenze. Python garantiert kein Überschreiben von Klartext im Speicher (S-09). D1 verliert über die Oberfläche eingegebene Anbieter-Schlüssel beim Neustart.

**Folgearbeiten:** `SecretPort`, `PepperRing` mit vier Backends; Migration `provider_secret_versions`, `key_owner`; `authn.rehash_api_key`; Runbooks «Pepper rotieren», «Schlüssel rotieren», «KEK-Rewrap», «Pepper wiederherstellen»; Testfälle PEP-01 bis PEP-04, D1-K-01; Startskript für D1-Secret-Dateien.

**Auswirkungen auf Sicherheit und Datenschutz:** neuer Fluss Gateway ↔ KMS (nur Schlüsselmaterial, keine Inhalte); neue Vertrauensgrenze KMS (Master v0.2 §02 «Secret Store»). Keine Inhalte, Treffer oder Prompt-Hashes in einem neuen Fluss.

### Kosten- und Betriebsfolgen (qualitativ; Zahlen im internen Dokument, nicht im Repo)

| Bereich | Folge |
|---|---|
| KMS-Aufrufe | ein Auspacken je externer Anfrage plus Ein-/Auspacken bei Verwaltung; Kosten je Aufruf je nach Anbieter |
| Latenz | ein Netzaufruf zum KMS je externer Anfrage; lokal (D1, D) keiner |
| Rotation | Pepper jährlich, Anbieter-Schlüssel durch Kunden, KEK per Rewrap; je Release in Staging geübt (Release Gate «Secret-Rotation») |
| Sicherung | Pepper und K-SIG in getrennter Verwahrung mit Vier-Augen-Zugriff; jährliche Wiederherstellungsübung |
| Rückfall B2 | eigener kritischer Dienst: Unseal, Hochverfügbarkeit, Backup, Upgrades; erheblich mehr Aufwand (A-1) |
| On-Prem | Verwahrung von Hauptschlüssel und Pepper beim Kunden; Verlust heisst Neuhinterlegung aller Anbieter-Schlüssel und Neuausgabe aller API-Schlüssel |

## Verträglichkeit mit anderen ADRs

| ADR | Verträglichkeit |
|---|---|
| ADR-005 RLS und DB-Rollen | `digest` und `pepper_version` liest nur `gw_authn_definer` über `authn.find_api_key`. E8 braucht `authn.rehash_api_key` mit Spaltenrecht `UPDATE (digest, pepper_version)` für `gw_authn_definer` (ÄV-AK-01); ADR-005 nennt das Recht noch nicht, Nachtrag bei DB-01. `provider_secret_versions` unter RLS `ENABLE`/`FORCE`. Zugangsdaten der sieben Login-Rollen als K-PLT im Secret Store mit Rotation (ADR-005 «Geheimnisse»). D1: keine Rollen in SQLite, Anbieter-Schlüssel ohnehin nicht in SQLite. |
| ADR-006 Auditintegrität | K-SIG nach E13: asymmetrisch, keine DB-Rolle hat Zugriff, `signing_key_id` je Checkpoint, alte öffentliche Schlüssel bleiben prüfbar. Verträglich mit ADR-006 Entscheid Nr. 12 und OP 1 a. Das Verfahren für `actor_ref` (ADR-006 Nr. 20) bleibt offen (Offener Punkt 4). |
| ADR-008 Offline-Deployment | E14: `local-envelope`, Pepper- und Hauptschlüsseldatei vom Installer, kein externer Dienst, offline (T15). ADR-008 übernimmt Installer, Verwahrung beim Kunden und RG-07. ADR-008 lag bei Abfassung noch nicht vor; Abgleich bei dessen Review. |
| ADR-004 Hosting | KMS-Anbieter folgt dem Hoster (E3); Kriterien (a) bis (h) gehören in die Hosting-Bewertung. |
| ADR-001 Modularer Monolith | Auspackrecht nur bei Prozessrolle `data` (bzw. Router nach E-03), Einpacken bei `control`; `control` hat kein Auspackrecht. |

## Widersprüche zu vorhandenen Konzeptdokumenten

| Nr. | Dokument und Stelle | Widerspruch | Auflösung |
|---|---|---|---|
| W1 | `docs/backlog/release-d1-demo.md` Annahme A2, D1-07 | Anbieter-Schlüssel «aus Umgebungsvariable oder Prozessspeicher» | Secret-Datei oder Prozessspeicher, keine Umgebungsvariable (`infrastrukturplanung.md` 9.1); A2 und D1-07 anpassen |
| W2 | `docs/design/providers/anbieter-schluesselverwaltung.md` 7 «Demo D1 konkret» | SQLite-Tabelle mit Chiffrat und Hauptschlüsseldatei | in D1 kein Anbieter-Schlüssel in SQLite (deckt sich mit D1-Checkliste Nr. 7 und Datenmodell 13.2); K3a nur für On-Prem |
| W3 | `docs/design/platform/auth/api-schluessel-format-und-speicherung.md` PE6 | Pepper beim ersten Start erzeugt, auch aus Umgebungsvariable | Startskript erzeugt vorab, Gateway startet ohne Pepper nicht (D1-01 Abnahme 3); keine Umgebungsvariable |
| W4 | `docs/security/sicherheitsinvarianten.md` INV-28 | «Provider-Secrets erscheinen nicht in der Datenbank» gegenüber Chiffrat in `provider_secret_versions` | ÄV-4 angenommen: kein Klartext und kein Klartext-DEK in der DB; Chiffrat mit eingepacktem DEK zulässig |
| W5 | `docs/infrastructure/infrastrukturplanung.md` 9.2 | Zwischenspeicher 5 Minuten (ANNAHME) | kein Zwischenspeicher im MVP (E5) |
| W6 | Master v0.2 §04 «Secret Exposure: kurzlebige Credentials» | BYOK-Schlüssel der Anbieter sind langlebig | Änderungsvorschlag: «kurzlebige Credentials, soweit der Anbieter sie unterstützt; sonst Rotation und sofortiger Widerruf» |
| W7 | Master v0.2 §05 `api_keys` | kein `pepper_version` | ÄV-AK-03 unterstützt; schliesst GAP-INF-08 (Teil Pepper) |
| W8 | `docs/infrastructure/infrastrukturplanung.md` 9.1 Klasse S-B | Pepper «verschlüsselt im privaten Betriebs-Repo» zulässig | Pepper in keinem Repository (E7, PE2): Git-Historie ist nicht löschbar, Rotation entfernt alte Werte nicht |
| W9 | `docs/architecture/api-vertrag.md` API-ABW-21, Datenmodell 10.1 | Zufallsteil Base64url | ÄV-AK-02 angenommen (Base62, Prüfsumme, 67 Zeichen) |
| W10 | `docs/quality/testfaelle/t12-restore-loeschung-rotation.md` Offener Punkt 4 | Pepper-Rotation ohne Testfälle | PEP-01 bis PEP-04 ergänzen T12 Ü3 |

## Quellen

Abruf, soweit nicht anders vermerkt, am 15.12.2026.

1. [Q1] OpenBao, Transit Secrets Engine: https://openbao.org/docs/secrets/transit/ («encryption as a service», Rewrap ohne Offenlegung des Klartexts, Schlüsselversionen, HMAC, Signatur)
2. [Q2] AWS KMS Developer Guide, Encryption context: https://docs.aws.amazon.com/kms/latest/developerguide/encrypt_context.html (Kontext als AAD, kryptografisch an das Chiffrat gebunden)
3. [Q3] Docker Docs, Secrets in Compose: https://docs.docker.com/compose/how-tos/use-secrets/ (Einbindung als Datei unter `/run/secrets/<secret_name>`, nur Linux-Container)
4. [Q4] PyPI, Paket `cryptography`, JSON-API: https://pypi.org/pypi/cryptography/json (aktuelle Version 51.0.1, Lizenz Apache-2.0 OR BSD-3-Clause)
5. [Q5] Übernommen aus `api-schluessel-format-und-speicherung.md`, nicht erneut geprüft: AWS KMS HMAC-Schlüssel (dort Q5), `hmac.compare_digest` (Q3), RFC 2104 (Q4)
6. [Q6] Exoscale Changelog, Key Management Service: https://changelog.exoscale.com/key-management-service-available/ (Ankündigung des Produkts; Funktionsumfang nicht geprüft)
7. Übernommen aus `infrastrukturplanung.md`, nicht erneut geprüft: OpenBao-Projektseite (dort Q28)
8. UNVERIFIZIERT (Modellwissen): Python-Standardbibliothek ohne AEAD-Chiffre; Ed25519 im gewählten KMS verfügbar; Eigenschaften (a) bis (h) je KMS-Kandidat
9. Eigene Prüfung: Prüflauf im Abschnitt Validierung

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | KMS-Anbieter für Variante A (Inhaber, mit ADR-004) | (a) KMS des gewählten Schweizer Hosters (C); (b) Secret Manager eines Hyperscalers (K4); (c) OpenBao Transit selbst betrieben (B2) | (a), sofern Kriterien E3 (a) bis (h) belegt; sonst (c) |
| 2 | KEK je Mandant in Variante A | (a) je Umgebung; (b) je Mandant | (a) im Pilot; (b) prüfen, sobald das KMS bekannt ist (ermöglicht Krypto-Löschung je Kunde) |
| 3 | Lesepfad des Chiffrats (mit E-03) | (a) eigene Router-DB-Rolle; (b) Übergabe durch das Gateway | (b) für das MVP |
| 4 | Verfahren für `actor_ref` (Datenmodell Abschnitt 9, ADR-006 Nr. 20) | (a) Surrogat; (d) HMAC über `actor_nonce` | mit Privacy Engineer entscheiden; Ablage von K-ACT ist hier festgelegt (E13); arbeitsrechtliche und rechtliche Prüfung erforderlich |
| 5 | Verwahrung der Pepper-Sicherung | (a) zweiter Verwaltungsbereich plus Offline-Hinterlegung; (b) nur zweiter Verwaltungsbereich | (a) |

## Auswirkungen auf das Backlog

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| D1-01 | Startskript erzeugt Secret-Dateien (Pepper v1, Admin-Passwort, Session-Schlüssel, Akteur-Schlüssel) einmalig, Rechte 0600; Start bricht ohne sie ab | Gate 1 | PEP-02 grün |
| D1-07, D1-09, D1-12 | Anbieter-Schlüssel nur aus Secret-Datei oder Prozessspeicher; SQLite ohne Schlüsselspalte; Oberfläche write-only mit Neustart-Hinweis | D1-01 | D1-K-01 grün |
| IAM-01 | E2, E7, E8 mit `PepperRing` | DB-01 | AK-T01 bis AK-T25, PEP-01 |
| ROUTE-01 | `SecretPort` mit Backends `kms`, `local-envelope`, `memory` | ADR-004, E-03 | PK-01 bis PK-07 |
| DB-01 | `provider_secret_versions`, `key_owner`, `authn.rehash_api_key`, Recht `UPDATE (digest, pepper_version)` | ADR-005 | Katalogtest grün |
| OPS-01 | Runbooks «Pepper rotieren», «Schlüssel rotieren», «KEK-Rewrap», «Pepper wiederherstellen»; Rotationsübung | ADR-004 | T12 Ü3 mit PEP-03, PEP-04 protokolliert |
| DOC-ADR007-01 (Vorschlag) | W1 bis W5, W8 bis W10 in den Dokumenten nachführen; W6, W7 als Änderungsvorschläge an die Spezifikation | Gate 1 | Dokumente konsistent |

## Offene Punkte

Siehe «Offene Punkte und Entscheidungen für den Auftraggeber», Nr. 1 bis 5. Nur Nr. 1 erfordert einen Entscheid des Inhabers.
