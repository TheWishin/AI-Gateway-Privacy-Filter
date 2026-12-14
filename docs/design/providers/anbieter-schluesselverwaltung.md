# Verwaltung der Anbieter-Schlüssel: Kundenschlüssel und LeLu-Schlüssel

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 Kommerzielle Hypothese (BYOK), §02 Stack-Vorschlag und ADR-007, §04 Auth und Schlüssel, Secret Exposure, Incident Response, §05 `provider_configs.secret_ref`, Retention, §06 `provider-configs` «Secret write-only», §07 Model Routes, §08 Varianten A/B und Baseline, §09 Rollen und Datenflüsse, T08, T10, T12, T15; INV-28, INV-29; Charter §13 (Demo D1)

## 1. Zweck und Abgrenzung

Dieses Dokument legt fest, wie Gateway AI die Zugangsschlüssel zu externen KI-Anbietern ablegt, verwendet, rotiert, widerruft und vernichtet. Es gilt für zwei Betriebsarten:

- **BYOK (Kundenschlüssel):** Der Kunde hinterlegt einen Schlüssel aus seinem eigenen Vertrag mit dem Anbieter.
- **LeLu-Schlüssel:** Die LeLu KLG stellt den Zugang aus ihrem Vertrag mit dem Anbieter bereit.

Nicht Gegenstand: Gateway-API-Schlüssel und Pepper (`docs/design/platform/auth/api-schluessel-format-und-speicherung.md`), Port und Fehlerklassen (`port-provider-adapter-und-fehlerklassen.md`), Preise, Margen und Vertragsinhalte (nur im internen Bereich, nicht im Repository), die rechtliche Rollenverteilung bei BYOK (Abschnitt 11, O-1).

Begriffe:

| Begriff | Bedeutung |
|---|---|
| Anbieter-Schlüssel | Geheimnis, mit dem der Adapter sich beim Anbieter authentisiert (API-Key, Token). Im Code `ProviderCredential`. |
| DEK | Datenschlüssel: zufälliger 256-Bit-Schlüssel, genau einer je Schlüsselversion, verschlüsselt den Anbieter-Schlüssel. |
| KEK | Schlüsselverschlüsselungsschlüssel: liegt im KMS (oder in der On-Prem-Variante beim Kunden), verschlüsselt den DEK. Verlässt das KMS nie. |
| AAD | Zusätzliche authentisierte Daten: nicht geheim, aber kryptografisch an das Chiffrat gebunden. |
| `SecretPort` | Interner Port, über den der Router den Klartext für genau einen Aufruf bezieht (`kanonisches-anfrage-und-antwortmodell.md` INV-CAN-03). |

## 2. Vergleich BYOK gegenüber LeLu-Schlüssel

| Merkmal | BYOK (Kundenschlüssel) | LeLu-Schlüssel |
|---|---|---|
| Besitzer des Schlüssels | Kunde (Konto und Vertrag beim Anbieter gehören dem Kunden) | LeLu KLG (Konto und Vertrag beim Anbieter gehören der LeLu) |
| Wer legt ihn an | Rolle Tenant owner oder Provider-Admin des Kunden über `POST /api/v1/provider-configs` | Plattformbetrieb der LeLu über einen getrennten Plattformweg, nicht über die Kunden-API |
| Ablage | Umschlagverschlüsselt (Abschnitt 3), Datensatz mit `tenant_id` des Kunden, AAD mit `tenant_id` und `provider_config_id` | Gleiches Verfahren. Je Mandant ein eigener Datensatz mit eigener `provider_config_id` und eigenem DEK, auch wenn derselbe Anbieter-Schlüssel mehreren Mandanten dient (Annahme, siehe Regel S-11) |
| Sichtbarkeit in der Oberfläche | Kunde sieht Status, Version, Zeitpunkt der Hinterlegung und letzten Verbindungstest, nie den Wert | Kunde sieht nur «Zugang durch LeLu», Anbieter, Region und Status; keine Versionsdetails des Plattformschlüssels |
| Abrechnungsbezug (ohne Beträge) | Anbieter rechnet direkt mit dem Kunden ab. `usage_daily` dient nur Quoten und Transparenz. | Anbieter rechnet mit der LeLu ab. `usage_daily` je Mandant ist Grundlage der Weiterverrechnung; Nutzung muss eindeutig einem Mandanten zuordenbar sein. |
| Rotation | Durch den Kunden: neuen Schlüssel beim Anbieter erzeugen, im Gateway als neue Version hinterlegen, testen, aktivieren, alten beim Anbieter löschen | Durch die LeLu nach Runbook in festem Takt (Annahme: höchstens 90 Tage) und bei Verdacht sofort (RB-04) |
| Widerruf | Kunde im Gateway (sofort wirksam) und zusätzlich beim Anbieter (nur der Kunde kann das) | LeLu im Gateway und beim Anbieter; betrifft je nach Zuschnitt (S-11) einen oder mehrere Mandanten |
| Auswirkung auf Audit | `admin_events` mit Akteur des Kunden; `request_events` mit `key_owner=customer` (ÄV-3) Plattformereignis in `platform_events`, nicht in `admin_events` des Mandanten (`mandantenkontext-token-bis-datenbank.md` MK-64); der Mandant sieht nur Status und Zeitpunkt des letzten Wechsels (Annahme); `request_events` mit `key_owner=lelu` (ÄV-3) |
| Fehler 401/403 des Anbieters | Hinweis an den Kunden: Schlüssel prüfen oder ersetzen | Betriebsalarm bei der LeLu; Kunde sieht nur «Anbieter vorübergehend nicht nutzbar» |
| Offboarding | Chiffrat und DEK vernichten; Kunde widerruft beim Anbieter selbst | Mandantenspezifischen Datensatz vernichten; dedizierten Anbieter-Schlüssel des Mandanten beim Anbieter widerrufen |
| Im Demo D1 | ja (einzige Betriebsart mit echten Anbietern, Charter §13) | nein |

**Änderungsvorschlag ÄV-1 (Datenmodell):** `provider_configs` erhält die Spalte `key_owner text NOT NULL CHECK (key_owner IN ('customer','lelu','none'))`; `none` gilt für den Demo-Anbieter und lokale Routen ohne Schlüssel (`secret_ref` NULL). Begründung: Rotation, Widerruf, Sichtbarkeit und Abrechnungsbezug hängen an dieser Unterscheidung; §05 kennt sie nicht.

**Änderungsvorschlag ÄV-3 (Audit):** `request_events` erhält die Metadaten `key_owner` und `secret_version` (ganzzahlig, kein Geheimnis). Begründung: Nach einem Widerruf oder Vorfall muss feststellbar sein, welche Anfragen mit welcher Schlüsselversion gesendet wurden; die Allowlist in §04 Audit nennt diese Felder nicht.

## 3. Umschlagverschlüsselung

### 3.1 Datenformat

**Änderungsvorschlag ÄV-2 (Datenmodell):** Neue Tabelle `provider_secret_versions`; `provider_configs.secret_ref` zeigt auf die aktive Version (Format `pcs/<provider_config_id>/v<n>`, passt zum CHECK des PostgreSQL-Schemas in `datenmodell-und-mandantentrennung.md`; das SQLite-Schema für D1 verlangt dagegen einen Konfigurationsnamen, siehe Abschnitt 7). Begründung: §05 nennt nur `secret_ref`; Versionierung ist für Rotation ohne Unterbruch und für die Infrastrukturoption K1 («Chiffrat in einer eigenen Tabelle», `infrastrukturplanung.md` 9.2) nötig.

**Änderungsvorschlag ÄV-4 (INV-28 präzisieren):** INV-28 (`sicherheitsinvarianten.md`) sagt, Provider-Secrets erscheinen nicht in der «Datenbank», und das Datenmodell halte nur `secret_ref`. Mit K1 liegt das Chiffrat aber in einer Tabelle derselben Datenbank. Vorschlag: INV-28 lautet «kein Klartext und kein Datenschlüssel im Klartext in der Datenbank; Chiffrat mit KMS-eingepacktem DEK in `provider_secret_versions` ist zulässig». Begründung: §04 verlangt «KMS-gestützte Verschlüsselung von Provider-Secrets», nicht eine bestimmte Ablage; ohne Präzisierung widersprechen sich INV-28 und die Empfehlung K1. Bis zur Entscheidung gilt die strengere Lesart als offen (O-8).

| Spalte | Inhalt |
|---|---|
| `tenant_id`, `provider_config_id`, `version` | Primärschlüssel; zusammengesetzter FK auf `provider_configs (tenant_id, id)` |
| `status` | `pending` (hinterlegt, ungetestet), `active`, `retired` (nach Rotation, nicht mehr verwendbar), `revoked`, `destroyed` |
| `ciphertext`, `nonce` | AES-256-GCM-Chiffrat des Anbieter-Schlüssels inklusive Tag; Nonce 96 Bit zufällig |
| `wrapped_dek` | DEK, verschlüsselt durch den KEK |
| `kek_ref`, `kek_version` | Referenz auf den KEK im KMS (keine Schlüsseldaten) |
| `aad_version` | Version des AAD-Aufbaus (Start: 1) |
| `created_by`, `created_at`, `activated_at`, `revoked_at`, `destroyed_at` | Lebenszyklus; `destroyed` setzt `ciphertext`, `nonce`, `wrapped_dek` auf NULL |

### 3.2 AAD

AAD Version 1 ist die UTF-8-Kodierung von:

`gateway-ai/provider-secret/v1|tenant=<tenant_id>|pc=<provider_config_id>|ver=<version>`

1. Die AAD wird bei jeder Entschlüsselung aus dem **serverseitigen** Mandantenkontext und der aufgelösten Route neu gebildet, nie aus Datenbankspalten des Chiffrats allein und nie aus Client-Werten.
2. Dieselbe AAD geht als Verschlüsselungskontext an das KMS beim Ein- und Auspacken des DEK (Annahme: das gewählte KMS unterstützt einen solchen Kontext; UNVERIFIZIERT (Modellwissen), Prüfung mit ADR-004/ADR-007).
3. Wirkung: Ein Chiffrat, das in die Zeile eines anderen Mandanten oder einer anderen Konfiguration kopiert wird, lässt sich nicht entschlüsseln (GCM-Tag schlägt fehl). Das ist die kryptografische Ergänzung zu RLS.

### 3.3 Ablauf

Schreiben (anlegen oder rotieren):

1. Control Plane prüft Scope `provider:manage`, Mandant und `If-Match`; nimmt den Schlüssel nur im Feld `secret` (`writeOnly`) entgegen.
2. Formprüfung lokal: Länge 16 bis 512 Zeichen, druckbares ASCII, kein Leerraum (Annahme; Anbieterformate werden nicht gegen echte Muster geprüft).
3. Neuen DEK aus `secrets.token_bytes(32)` erzeugen; Anbieter-Schlüssel mit AES-256-GCM, Zufallsnonce und AAD verschlüsseln.
4. DEK beim KMS mit dem KEK und derselben AAD einpacken lassen; Klartext-DEK sofort verwerfen.
5. Zeile mit `status=pending` schreiben, `admin_event` ohne Geheimnis schreiben. Antwort enthält nur `secret_status`, `version`, `created_at`.

Lesen (je Anfrage an einen Anbieter):

1. Router hat die Route aus dem Policy-Snapshot aufgelöst und das Egress-Gate passiert (L9).
2. `SecretPort.get(tenant_id, provider_config_id)` lädt die Zeile mit `status=active` unter RLS. Nur der Verbindungstest (Abschnitt 5) darf ausdrücklich eine Version mit `status=pending` anfordern (`version=<n>`); der normale Anfragepfad nie.
3. KMS packt den DEK mit der neu gebildeten AAD aus; lokal wird der Anbieter-Schlüssel entschlüsselt.
4. Ergebnis ist ein `ProviderCredential` (`repr` unterdrückt), das nur an `build_request` geht und nach dem Aufruf verworfen wird.
5. Jeder Fehler in 2 bis 4 wird zu `ProviderConfigError("credential_unavailable")`, Sendezustand «sicher nicht gesendet», öffentlich 502 `PROVIDER_ERROR` (Port-Dokument, Abschnitt 5 und O-1).

```mermaid
sequenceDiagram
    autonumber
    participant CP as Control Plane
    participant DB as Datenbank (RLS)
    participant K as KMS (KEK)
    participant R as Router / SecretPort
    participant A as Adapter
    participant P as Anbieter
    Note over CP,K: Schreiben: anlegen oder rotieren
    CP->>CP: DEK erzeugen, Schlüssel mit AES-256-GCM und AAD verschlüsseln
    CP->>K: DEK einpacken (AAD als Kontext)
    K-->>CP: wrapped_dek
    CP->>DB: ciphertext, nonce, wrapped_dek, kek_ref, status=pending
    Note over R,P: Lesen: je Anfrage nach dem Egress-Gate
    R->>DB: aktive Version laden (tenant_id aus Server-Kontext)
    DB-->>R: ciphertext, nonce, wrapped_dek
    R->>K: DEK auspacken (AAD neu gebildet)
    alt KMS nicht erreichbar oder AAD falsch
        K-->>R: Fehler
        R-->>R: credential_unavailable, keine Verbindung zum Anbieter
    else Erfolg
        K-->>R: DEK (nur im Speicher)
        R->>R: Schlüssel entschlüsseln, DEK verwerfen
        R->>A: build_request(payload, target, ProviderCredential)
        A->>P: HTTPS mit Schlüssel im Auth-Header des Anbieters
        R->>R: ProviderCredential verwerfen
    end
```

### 3.4 Trennung je Mandant

| Ebene | Mechanismus |
|---|---|
| Zeile | `tenant_id` als erste Schlüsselspalte, RLS `ENABLE` und `FORCE` (§05) |
| Kryptografie | eigener DEK je Schlüsselversion; AAD bindet an `tenant_id` und `provider_config_id` |
| KEK | Variante A (logische Trennung): ein KEK je Umgebung. Variante A mit dediziertem Stack und Variante B: eigener KEK je Kunde (`bereitstellungsvarianten.md`, Zeile «Geheimnisspeicher») |
| Laufzeit | kein mandantenübergreifender Zwischenspeicher von Klartext oder DEK |

## 4. Verbindliche Regeln

| Nr. | Regel | Quelle | Nachweis |
|---|---|---|---|
| S-01 | Kein Anbieter-Schlüssel ist nach der Hinterlegung über API oder Oberfläche lesbar, auch nicht teilweise (keine letzten Zeichen, kein Hash, kein Präfix). Antworten zeigen nur `secret_status` (`missing`, `pending`, `active`, `revoked`), `version`, Zeitpunkte. | §06 «Secret write-only», §07 «keine Secret-Anzeige nach Erstellung», INV-29 | OpenAPI `writeOnly`; Antwortmodell ohne Secret-Feld; T08 mit Canary |
| S-02 | Kein Anbieter-Schlüssel, DEK oder entschlüsselter Wert in Logs, Traces, Metriken, Fehlermeldungen, Exceptions, Absturzberichten, Audit oder Analytics. Kryptografische Fehler werden in geschlossene Reason-Codes übersetzt; Original-Exceptions werden nicht verkettet ausgegeben. | §04 Secret Exposure, Audit und Fehler | Canary-Suche in allen Senken (T08), Review |
| S-03 | Kein Anbieter-Schlüssel in Code, Images, Compose-Dateien, Umgebungsvariablen oder Repository. KEK-Zugang des Prozesses kommt zur Laufzeit als Datei aus einem tmpfs (Secret injection). | §04, §08 Baseline, INV-28 | Secret-Scan in CI, Image-Scan |
| S-04 | Entschlüsselt wird nur in der Provider-Schicht und nur für genau einen Anbieteraufruf, nachdem das Egress-Gate die Anfrage freigegeben hat. Control Plane und Privacy Engine können nicht entschlüsseln (mit KMS: nur Berechtigung zum Einpacken, nicht zum Auspacken). Bei lokalem Hauptschlüssel (K3a) gilt das nur, wenn allein der Prozess der Provider-Schicht die Hauptschlüssel-Datei erhält und auch das Einpacken dort erfolgt (Abschnitt 7). | §04 Least Privilege | KMS-Rechte je Workload; Test: Control-Plane-Rolle erhält Fehler beim Auspacken |
| S-05 | Keine Pass-through-Authorization: Der `Authorization`-Header des Clients und jeder vom Client gesendete Anbieter-Header wird nie weitergegeben. Die Authentisierung beim Anbieter entsteht allein aus `ProviderCredential`. | §04, §06 «nie Provider-Key», Port P-07 | Test: Gateway-Token und Client-Header erscheinen nicht am Fake Provider |
| S-06 | Ein Anbieter-Schlüssel im Prompt ist Inhalt und wird von der Erkennung als SECRET gesperrt, nicht als Zugangsdatum verwendet. | §03 Datenklassen | T01 mit synthetischem Schlüssel aus `text_parts` |
| S-07 | Fail closed: Secret Store, KMS oder Datenbank nicht verfügbar, AAD falsch, Version nicht `active` → keine Verbindung zum Anbieter, kein Ausweichen auf einen anderen Schlüssel, eine andere Route oder einen anderen Anbieter. | Leitplanken, §06 Fehlervertrag | T03/T10-Variante «KMS down» |
| S-08 | Kein Zwischenspeicher für Klartext-Schlüssel im MVP. Siehe O-3 zur Option eines kurzen Speichers. | Annahme, Abweichung von `infrastrukturplanung.md` 9.2 (dort 5 Minuten als ANNAHME) | Code-Review |
| S-09 | Klartext wird so kurz wie möglich gehalten (`bytes` bis zum Header-Bau, keine Kopien in Strukturen mit Textdarstellung). Python garantiert kein Überschreiben des Speichers; Swap und Core Dumps sind deaktiviert (Restrisiko nach §02 Schritt 8). | §02, §08 | Konfigurationsprüfung |
| S-10 | Jede Mutation erzeugt ein Audit-Ereignis (Aktion, `provider_config_id`, `version`, `key_owner`, Ergebnis) ohne Geheimnis: bei BYOK ein `admin_event` im Mandanten, bei LeLu-Schlüsseln ein `platform_events`-Eintrag (MK-64); Lesezugriffe des Routers erzeugen kein Einzelereignis, werden aber als Metrik ohne Labels mit Inhalt gezählt. | §04 Audit, §06 «Mutationen auditieren» | Audit-Test |
| S-11 | Annahme: LeLu-Schlüssel werden beim Anbieter je Mandant getrennt (eigener Schlüssel oder eigenes Projekt je Mandant), soweit der Anbieter das anbietet (UNVERIFIZIERT (Modellwissen)). Sonst teilen sich Mandanten einen Schlüssel und ein Widerruf trifft alle; das ist im Mandanten nicht sichtbar, aber im Plattformregister dokumentiert. | §04 Tenant Escape, §09 Subprozessoren | Plattformregister |
| S-12 | Die Formprüfung beim Anlegen ruft keinen externen Dienst auf. Ein Aufruf beim Anbieter erfolgt nur als ausdrücklich ausgelöster Verbindungstest (Abschnitt 5). | §03 «Keine echte Schlüsselvalidierung gegen externe Dienste» (sinngemäss) | Test: Anlegen erzeugt keinen Egress |

## 5. Lebenszyklus

| Schritt | Auslöser und Rolle | Ablauf | Zustand danach | Audit |
|---|---|---|---|---|
| Anlegen | Kunde (BYOK) mit `provider:manage`; LeLu-Plattformbetrieb (LeLu-Schlüssel) | Formprüfung, Umschlagverschlüsselung (3.3), Version 1 | Version `pending`; `provider_configs.status` bleibt `draft` | `provider_secret.created` |
| Prüfen | dieselbe Rolle, ausdrücklich ausgelöst | Verbindungstest mit festem synthetischem Text (z. B. «Verbindungstest. Antworte mit OK.»), `max_tokens` höchstens 16, über die normale Pipeline inklusive Egress-Gate und Audit, aber über eine interne Testroute dieser Konfiguration, die nicht in `GET /v1/models` erscheint und keine Freigabe voraussetzt (Annahme; sonst Zirkelschluss mit Regel 2 unten); Ergebnis nur `ok` oder Reason-Code (`upstream_auth_failed`, `timeout`, …), nie Antworttext oder Anbieter-Fehlertext | bei Erfolg Version `active`, vorherige Version `retired`; bei Fehler bleibt `pending` | `provider_secret.tested` mit Ergebnis; erzeugt `usage_daily`-Eintrag (gekennzeichnet als Test, Annahme) |
| Rotieren | BYOK: Kunde; LeLu: Plattformbetrieb nach Takt oder Vorfall | Neue Version anlegen und prüfen; Aktivierung atomar (eine Transaktion setzt neue Version `active`, alte `retired`). Laufende Anfragen beenden mit der Version, die sie geladen haben. Danach alten Schlüssel beim Anbieter löschen (nur der Besitzer kann das). | eine Version `active` | `provider_secret.rotated` |
| KEK-Rotation | Plattformbetrieb | Nur `wrapped_dek` neu einpacken (KMS-Rewrap), Chiffrat bleibt; alte KEK-Version erst deaktivieren, wenn keine Zeile sie mehr nutzt | unverändert | `platform_events` |
| Widerrufen | BYOK: Kunde; LeLu: Plattformbetrieb; Vorfall: RB-04 | Version `revoked`, sofort wirksam für neue Anfragen; `provider_configs.status` auf `disabled`, bis eine neue Version aktiv ist. Kein automatischer Ersatz. Beim Anbieter widerrufen (Besitzer). Bereits gesendete Anfragen sind nicht rückholbar. | keine aktive Version → Route liefert 502 `PROVIDER_ERROR` mit `credential_unavailable` | `provider_secret.revoked`; bei Vorfall zusätzlich Incident-Protokoll |
| Löschen bei Offboarding | Deletion Job (§05) | Alle Versionen `destroyed`: `ciphertext`, `nonce`, `wrapped_dek` auf NULL; Zeilen als Grabstein bis Fristende; bei eigenem KEK je Kunde KEK zur Vernichtung einplanen | `destroyed` | `deletion_jobs` mit Bestätigung |

Ergänzende Regeln:

1. Höchstens eine Version je Konfiguration ist `active`; durchgesetzt mit partiellem Unique-Index `(tenant_id, provider_config_id) WHERE status='active'`.
2. Eine Route darf erst `approved` werden, wenn eine Version `active` ist und der letzte Verbindungstest erfolgreich war (Ergänzung zur Freigabe in `datenmodell-und-mandantentrennung.md`).
3. `retired` ist nicht wiederverwendbar; ein Zurück auf einen alten Schlüssel erfolgt als neue Version (nachvollziehbare Historie).
4. Ein `upstream_auth_failed` im Betrieb widerruft nicht automatisch, sondern löst Alarm und Hinweis aus (Port-Dokument, Abschnitt 5, Regel 6).
5. Backups enthalten nur Chiffrat und `wrapped_dek`. Ein Restore wendet Widerrufe und Löschungen aus dem Sperr- und Löschjournal erneut an (GAP-DATA-08), bevor die externe Route freigegeben wird.

## 6. Verhalten bei nicht verfügbarem Secret Store

| Situation | Verhalten | Öffentliche Antwort | Betrieb |
|---|---|---|---|
| KMS nicht erreichbar oder Zeitüberschreitung (Startwert 2 s, Annahme) | kein Auspacken, keine Anbieterverbindung, keine Wiederholung über eine andere Route | 502 `PROVIDER_ERROR` (Reason intern `credential_unavailable`) | Alarm; `/health/ready` meldet «extern nicht bereit», lokale Route und Vorschau bleiben nutzbar |
| Datenbank nicht erreichbar | wie oben | wie oben (oder vorher 503 durch Policy-Snapshot) | Alarm |
| AAD oder GCM-Tag ungültig | wie oben, zusätzlich Integritätsalarm (mögliche Manipulation oder Fehlzuordnung) | wie oben | Sicherheitsereignis S2 (Annahme) |
| Keine aktive Version | wie oben | wie oben; Oberfläche zeigt «Für diesen Anbieter ist kein gültiger Schlüssel hinterlegt.» | kein Alarm bei BYOK, Alarm bei LeLu-Schlüssel |
| KMS beim Anlegen nicht erreichbar | nichts wird gespeichert, Eingabe wird verworfen | 503 (Fehlercode offen, O-7), Kunde gibt den Schlüssel später erneut ein | – |

Wiederholung: Der Bezug des Schlüssels liegt vor dem Senden. Eine einmalige Wiederholung des KMS-Aufrufs innerhalb der Frist ist zulässig, weil nachweislich nichts an den Anbieter ging (§06 «begrenzte Wiederholung nur für eindeutig nicht gesendete Requests»).

## 7. Variante ohne Cloud-KMS (Single-Tenant und On-Prem)

| Option | Beschreibung | Vorteile | Nachteile |
|---|---|---|---|
| K3a Lokaler Hauptschlüssel als Datei | KEK als 256-Bit-Datei, vom Kunden bereitgestellt, als Compose-Secret in tmpfs mit Rechten 0400, nur im Prozess der Provider-Schicht eingebunden; Ein- und Auspacken lokal mit AES-256-GCM und derselben AAD. Weil ein symmetrischer KEK zum Einpacken und Auspacken taugt, übergibt die Control Plane den neuen Schlüssel über einen internen Aufruf `SecretPort.put` an die Provider-Schicht, die DEK erzeugt und einpackt (S-04) | kein Zusatzdienst, offline (T15), gleicher `SecretPort` | Schutz des Hauptschlüssels hängt am Host des Kunden; Verlust = alle Anbieter-Schlüssel neu hinterlegen; Trennung Control Plane und Provider-Schicht nur so stark wie die Prozesstrennung auf demselben Host |
| K3b Hardwaregebundener Hauptschlüssel | KEK in TPM oder HSM des Kunden | Schlüssel nicht als Datei kopierbar | Hardware- und Treiberabhängigkeit; Aufwand für Tests und Support |
| K2 Vorhandener Secret-Dienst des Kunden | z. B. OpenBao oder ein bestehender Vault-Dienst mit Transit-Engine (Verschlüsselung als Dienst; Quelle: https://openbao.org/docs/secrets/transit/, abgerufen 15.12.2026) | Kunde behält gewohnte Verwahrung und Audit | eigener kritischer Dienst; Adapter je Produkt |

**Empfehlung:** K3a als Standard für Variante B. K2 als Option, wenn der Kunde einen solchen Dienst bereits betreibt. Alle Optionen hinter demselben `SecretPort` (übereinstimmend mit `infrastrukturplanung.md` 9.2). Hauptschlüssel-Rotation in Variante B per Runbook mit Rewrap aller `wrapped_dek` (RG-07 in `bereitstellungsvarianten.md`). Die AES-GCM-Primitive stammt aus einer geprüften Bibliothek (die Python-Standardbibliothek bietet keine; Auswahl per Lizenz- und Versionsprüfung, nicht Gegenstand dieses Dokuments).

Demo D1 (kein Produktivsystem, nur synthetische Daten): Die Umschlagverschlüsselung wird im Demo **nicht** umgesetzt. Es gilt der bereits dokumentierte Entscheidvorschlag (`release-d1-demo.md` A2, `datenmodell-und-mandantentrennung.md` Abschnitt 16 Nr. 15): (a) Schlüssel beim Start aus der Konfiguration, die Oberfläche zeigt nur den Status; (b) zusätzlich für die Vorführung Eingabe in der Oberfläche, nur im Arbeitsspeicher bis zum Neustart. Kein Schlüssel, auch kein Chiffrat, in SQLite; `provider_configs.secret_ref` ist dort nur der Name eines Konfigurationseintrags (CHECK im D1-Schema). Begründung: Ein verschlüsselter Speicher mit dem Hauptschlüssel auf demselben Host bringt im Demo wenig Schutz und ein zusätzliches Kryptografie-Paket. Ergänzung dieses Dokuments: Für (a) eine Datei als Compose-Secret statt einer Umgebungsvariablen (`infrastrukturplanung.md` 9.1, S-03); Demo-Anbieter ohne Schlüssel (`key_owner='none'`); echte Anbieter nur mit Kundenschlüssel und synthetischen Texten. Regeln S-01, S-02, S-05, S-06, S-07 und S-12 gelten auch im Demo.

## 8. Beispiele (synthetisch)

Anlegen (Anfrage, gekürzt; der Schlüsselwert ist bewusst kein Echtformat):

```json
{"name":"Anbieter Test","adapter_type":"openai","endpoint_ref":"openai-default","secret":"FAKE-NOT-A-KEY-0000"}
```

Antwort auf `GET /api/v1/provider-configs/{id}`:

```json
{"id":"7b1e0c2a-0000-4000-8000-000000000001","name":"Anbieter Test","adapter_type":"openai","key_owner":"customer","status":"draft","secret_status":"pending","secret_version":1,"secret_set_at":"2026-12-14T10:00:00Z","last_test":null}
```

Echte Schlüsselformate werden nur beschrieben (`<präfix>…`); Testvektoren mit schlüsselähnlichen Werten verwenden `text_parts` (Charter §11).

## 9. Prüffälle (Ergänzung zu T08, T10, T12)

| ID | Fall | Erwartung |
|---|---|---|
| PK-01 | Chiffrat von Mandant A in Zeile von Mandant B kopieren | Entschlüsselung schlägt fehl, kein Egress, Integritätsalarm |
| PK-02 | KMS gestoppt, Anfrage an externe Route | 502 `PROVIDER_ERROR`, Fake Provider ohne Verbindung |
| PK-03 | Client sendet zusätzlich einen anbieterähnlichen Auth-Header | Header erscheint nicht am Fake Provider |
| PK-04 | Canary-Schlüssel hinterlegen, alle Senken durchsuchen | Canary nur als Chiffrat in der DB, sonst nirgends |
| PK-05 | Widerruf während Last | ab Commit keine neue Anfrage mit alter Version |
| PK-06 | Control-Plane-Rolle versucht Auspacken | KMS verweigert |
| PK-07 | Rotation mit fehlgeschlagenem Test | alte Version bleibt aktiv, neue bleibt `pending` |

## 10. Auswirkungen auf das Backlog

- ROUTE-01: `SecretPort` mit KMS-Adapter (K1) und lokalem Adapter (K3a); Prüffälle PK-01 bis PK-07.
- DB-01: ÄV-1 (`key_owner`) und ÄV-2 (`provider_secret_versions`) als Migration; partieller Unique-Index.
- API-01 und UI-01: Felder `secret_status`, `secret_version`, `last_test`; Endpunkt für Verbindungstest; Oberflächentexte nach Hausstil.
- OPS-01: Runbook Rotation (BYOK-Anleitung für Kunden, LeLu-Takt), KEK-Rewrap, RB-04 um Anbieter-Schlüssel ergänzen.
- Demo D1: nur BYOK, Schlüssel aus Konfigurationsdatei oder nur im Arbeitsspeicher (Abschnitt 7); keine Umschlagverschlüsselung, kein Schlüssel in SQLite.

## 11. Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| O-1 | Rollen bei BYOK: Wer ist gegenüber dem Anbieter Vertragspartner und wer Auftragsbearbeiter, wie verläuft die Weisungskette (Master §09)? Gilt analog für LeLu-Schlüssel (LeLu als Vertragspartner des Anbieters). | – | **Rechtliche Prüfung erforderlich**; bis dahin keine Aussagen dazu in Kundentexten |
| O-2 | KEK je Kunde in Variante A (logisch getrennt) | (a) ein KEK je Umgebung (b) KEK je Mandant | (a) für Pilot; (b) prüfen, sobald das KMS des Hosters bekannt ist, weil (b) Krypto-Löschung auch in Backups ermöglicht (ADR-007; Empfehlung E-09 in `bereitstellungsvarianten.md`) |
| O-3 | Zwischenspeicher für entschlüsselte Schlüssel | (a) keiner (b) bis 5 Minuten mit sofortiger Leerung bei Widerruf (`infrastrukturplanung.md` 9.2) | (a) im MVP; (b) nur, wenn gemessene KMS-Latenz oder -Verfügbarkeit das verlangt, dann mit Test PK-05 |
| O-4 | Lesepfad des Chiffrats: eigene Router-DB-Rolle oder Übergabe durch das Gateway | siehe `infrastrukturplanung.md` 9.2 (a)/(b) | gemeinsam mit E-03 und ADR-007 entscheiden; dieses Dokument setzt nur voraus, dass nur die Provider-Schicht auspacken darf |
| O-5 | Trennung der LeLu-Schlüssel je Mandant beim Anbieter (S-11) | (a) je Mandant (b) je Umgebung | (a), soweit die Anbieter es unterstützen; je Anbieter verifizieren (UNVERIFIZIERT) |
| O-6 | Kennzeichnung von Verbindungstests in `usage_daily` und Audit | eigenes Feld oder eigener `event_type` | mit Track Observability abstimmen |
| O-7 | Öffentlicher Fehlercode bei nicht verfügbarem KMS oder Secret Store: Port-Dokument O-1 empfiehlt 502 `PROVIDER_ERROR`, `nfr-verfuegbarkeit-und-wiederherstellung.md` OP-04 empfiehlt 503 `SERVICE_UNAVAILABLE` (nicht in §06); beim Anlegen gibt es in §06 keinen passenden 503-Code | (a) 502 im Anfragepfad, 503 mit neuem Code beim Anlegen (b) überall 503 mit neuem Code (Änderung §06) | (a) für das MVP; Entscheid gemeinsam mit API-Vertrag und Port-Dokument |
| O-8 | Lesart von INV-28 «nicht in der Datenbank» gegenüber K1 (Chiffrat in eigener Tabelle) | (a) ÄV-4 annehmen (b) Chiffrat ausserhalb der Datenbank (K2 oder eigener Speicher) | (a); Entscheid mit ADR-007 durch Security Engineer |
