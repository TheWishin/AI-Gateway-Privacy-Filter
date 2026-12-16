# API-Schlüssel: Erstellung, Rotation, Ablauf und Widerruf

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 P01, §04 «Auth und Schlüssel» und «Observability und Audit» (Allowlist), §05 Tabellen `api_keys` und `admin_events`, §05 Retention, §06 Control Plane, §07 «API Keys», §10 T06 und T12; GAP-DATA-08, GAP-DATA-17, GAP-RA-29; API-ABW-05, API-ABW-21, API-ABW-28

## 1. Zweck und Abgrenzung

Dieses Dokument legt den Lebenszyklus der Gateway-API-Schlüssel fest: Zustände, Übergänge, Laufzeiten, Rotation mit Überlappung, Wirksamkeit des Widerrufs, Verhalten nach Restore und Audit-Ereignisse.

Nicht Gegenstand: Textformat, Prüfsumme, HMAC-Verfahren und Pepper. Diese stehen in `api-schluessel-format-und-speicherung.md` (Regeln P01 bis P14, RO1 bis RO7, G1 bis G7); dieses Dokument baut darauf auf und widerspricht ihm nicht. Scopes liegen am Dienstkonto (GAP-DATA-17, Teil Scopes, wie dort übernommen).

Ausgangslage:

| Quelle | Festlegung | Folge für dieses Dokument |
|---|---|---|
| §04 | «Rotation und sofortiger Widerruf», «einmal anzeigen» | Regeln W1 bis W8, E1 bis E6 |
| §05 `api_keys` | `expires_at`, `revoked_at`; Ablauf dort nicht als Pflicht markiert | GAP-DATA-17: Ablauf ist Pflicht (Abschnitt 4) |
| Datenmodell (DDL) | `expires_at NOT NULL`, `CHECK (expires_at > created_at)`; Trigger erlaubt nur `revoked_at` (einmal) und `last_used_on` als Änderung | kein Verlängern; Rotation braucht ein zusätzliches Feld (ÄV-LZ-01) |
| OpenAPI `createApiKey` | `expires_in_days` Pflicht, 1 bis 365; Rotation = «neu erstellen, Clients umstellen, alt widerrufen» | manuelle Rotation bleibt gültig; geführte Rotation als Ergänzung |
| API-ABW-05 | `keys:manage` nur per Sitzung, nie per API-Schlüssel | ein Schlüssel kann keinen Schlüssel erzeugen, rotieren oder widerrufen |
| API-ABW-28 | `DELETE /api/v1/keys/{key_id}` idempotent, ohne `If-Match` | Notfallwiderruf scheitert nie an einer Vorbedingung |
| Format-Dokument P14 | kein Zwischenspeicher für Prüfergebnisse | Messvorgabe Widerruf in Abschnitt 6 |

## 2. Zustände

Der Zustand wird nicht gespeichert, sondern bei jeder Prüfung aus den Spalten abgeleitet. Damit gibt es keinen Job, dessen Ausfall einen Schlüssel länger gültig liesse.

Abgeleitete Grössen:

- `effective_end = min(expires_at, retire_at)`; `retire_at` ist das Ende einer geführten Rotation (ÄV-LZ-01), sonst leer.
- `warn_window = 14 Tage` (Annahme, Abschnitt 4).

| Zustand | Bedingung (in dieser Reihenfolge geprüft) | Nutzbar | Anzeige §07 |
|---|---|---|---|
| widerrufen | `revoked_at IS NOT NULL` | nein | «Widerrufen am …» |
| abgelaufen | `now() >= effective_end` | nein | «Abgelaufen am …» |
| läuft ab | `retire_at IS NOT NULL` oder `now() >= effective_end − warn_window` | ja | «Läuft ab am …», Hinweis auf Rotation |
| aktiv | sonst | ja | «Aktiv bis …» |

Hinweis zur Reihenfolge: Ein abgelaufener Schlüssel, der danach widerrufen wird, zeigt «widerrufen». Für die Nutzbarkeit ist das gleichgültig; für das Audit ist der Widerruf das jüngere Ereignis.

```mermaid
stateDiagram-v2
    direction LR
    state "aktiv" as aktiv
    state "läuft ab" as laeuft_ab
    state "abgelaufen" as abgelaufen
    state "widerrufen" as widerrufen

    [*] --> aktiv : erstellt, Laufzeit > 14 Tage
    [*] --> laeuft_ab : erstellt, Laufzeit ≤ 14 Tage
    aktiv --> laeuft_ab : Warnfenster erreicht (Zeit)
    aktiv --> laeuft_ab : geführte Rotation gestartet (retire_at gesetzt)
    laeuft_ab --> abgelaufen : effective_end erreicht (Zeit)
    aktiv --> widerrufen : DELETE /keys/{id}
    laeuft_ab --> widerrufen : DELETE /keys/{id}
    abgelaufen --> widerrufen : DELETE /keys/{id} (nur Dokumentation)
    abgelaufen --> [*] : Offboarding löscht Zeile
    widerrufen --> [*] : Offboarding löscht Zeile
```

Übergangsregeln:

| Nr. | Regel |
|---|---|
| Z1 | Es gibt keinen Übergang zurück: kein Verlängern, kein Reaktivieren, kein Aufheben eines Widerrufs. `expires_at`, `retire_at` und `revoked_at` werden höchstens einmal gesetzt (Trigger im DDL, für `retire_at` ergänzt nach ÄV-LZ-01). |
| Z2 | Ein direkter Übergang aktiv → abgelaufen ist nicht möglich, weil das Warnfenster immer vor `effective_end` liegt und `retire_at` höchstens 168 Stunden nach dem Setzen liegt (R4). |
| Z3 | Zeitgesteuerte Übergänge brauchen keinen Job. Massgeblich ist die Uhr der Datenbank (`now()` in `authn.find_api_key`), nicht die Uhr der Gateway-Instanz. So entscheiden alle Instanzen gleich. |
| Z4 | Ein deaktiviertes Dienstkonto oder ein gesperrter Mandant ändert den Zustand des Schlüssels nicht, macht ihn aber unbrauchbar (Format-Dokument P11, Grund `principal_inactive`). Wird ein Dienstkonto gelöscht oder ein Mandant offboardet, werden vorher alle nutzbaren Schlüssel widerrufen (Grund `service_account_removed` bzw. `tenant_offboarding`). |

## 3. Erstellung und einmalige Anzeige

| Nr. | Regel |
|---|---|
| E1 | Erstellen nur über `POST /api/v1/service-accounts/{id}/keys` mit Sitzung, CSRF-Token und Scope `keys:manage` (API-ABW-05). Das Dienstkonto muss zum Mandanten der Sitzung gehören (sonst 404) und aktiv sein. |
| E2 | Pflichtfeld `expires_in_days` (1 bis 365, OpenAPI). Der Server berechnet `expires_at = now() + expires_in_days` in UTC. Ein Schlüssel ohne Ablauf wird nicht angeboten. |
| E3 | Der Klartext erscheint genau einmal: im Feld `secret` der Antwort 201 (`ApiKeyCreated`), mit `Cache-Control: no-store`. Kein anderer Endpunkt, keine Liste, kein Export, kein Supportwerkzeug und kein Admin kann ihn später abrufen; der Server besitzt ihn nach dem Senden der Antwort nicht mehr. |
| E4 | Der Klartext erscheint nie in Logs, Traces, Metriken, Fehlermeldungen, `admin_events`, `request_events`, im Sperr- und Löschjournal oder in Backups (Format-Dokument G1, G6). Die Antwortserialisierung ist der einzige Ort, an dem der Klartext ein Objekt verlässt; das Objekt hat eine `__repr__` ohne Inhalt. |
| E5 | Die Oberfläche zeigt den Schlüssel standardmässig verdeckt mit «Anzeigen» und «Kopieren» (§07, RISK-UX-10) und den Hinweis: «Dieser Schlüssel wird nur jetzt angezeigt. Speichern Sie ihn in Ihrem Passwort- oder Secret-Speicher.» Beim Schliessen des Dialogs wird der Wert aus dem Zustand der Oberfläche entfernt; er wird nie in `localStorage`, `sessionStorage` oder der URL abgelegt. |
| E6 | Die Erstellung ist nicht idempotent (OpenAPI). Geht die Antwort verloren, existiert ein Schlüssel mit unbekanntem Geheimnis; er erscheint in der Liste und wird widerrufen. Ein Idempotenz-Speicher müsste das Geheimnis halten und ist deshalb ausgeschlossen. |

## 4. Ablauf

Entscheid zu GAP-DATA-17 (Teil Ablauf): **Ablauf ist Pflicht.** Begründung: §04 nennt «kurzlebige Credentials» als Massnahme gegen Secret Exposure; die Pepper-Rotation (Format-Dokument RO4) setzt eine obere Schranke der Schlüssellaufzeit voraus; Datenmodell, API-Vertrag (OP-API-11) und OpenAPI sehen dasselbe vor.

| Nr. | Regel | Wert | Kennzeichnung |
|---|---|---|---|
| A1 | Höchstlaufzeit | 365 Tage | Annahme; Begründung: deckt einen jährlichen Wartungszyklus bei Kunden ab und begrenzt die Lebensdauer einer Pepper-Version auf ein Jahr (RO4) |
| A2 | Standardlaufzeit (Vorbelegung in der Oberfläche) | 90 Tage | Annahme; Begründung: vierteljährlicher Wechsel ist im Betrieb planbar und begrenzt das Zeitfenster eines unbemerkt abgeflossenen Schlüssels auf höchstens drei Monate |
| A3 | Mindestlaufzeit | 1 Tag | aus OpenAPI übernommen |
| A4 | Warnfenster «läuft ab» | 14 Tage vor `effective_end` | Annahme; Begründung: zwei Arbeitswochen genügen für Umstellung und Freigabe beim Kunden |
| A5 | Abgelaufene Schlüssel werden nicht verlängert (Z1); Ersatz nur durch einen neuen Schlüssel. | – | – |
| A6 | Benachrichtigung bei Eintritt in «läuft ab»: im MVP nur Anzeige in Übersicht und Schlüsselliste; E-Mail-Hinweis ist offen (OP-LZ-03). | – | – |
| A7 | Ein Mandant kann die Höchstlaufzeit für sich herabsetzen, nicht erhöhen. Im MVP nicht umgesetzt (OP-LZ-04). | – | – |

Recherche zur Einordnung: OWASP empfiehlt «explicit validity bounds» und Rotation nach Risiko «rather than an arbitrary calendar schedule» [Q2]. Die Werte A1, A2 und A4 sind deshalb Startwerte, keine Normvorgabe; sie werden nach dem Pilot überprüft.

## 5. Rotation

Zwei Wege, beide mit denselben Grenzen:

- **Manuell (bereits im OpenAPI):** neuen Schlüssel erstellen, Clients umstellen, alten Schlüssel widerrufen. Die Überlappung dauert, bis der Kunde widerruft, höchstens bis zum Ablauf des alten Schlüssels.
- **Geführt (Änderungsvorschlag ÄV-LZ-01):** `POST …/keys` mit `rotates_key_id` und optional `overlap_hours`. Der Server erstellt den neuen Schlüssel und setzt beim alten `retire_at` in derselben Transaktion. Danach endet der alte Schlüssel ohne weiteres Zutun.

| Nr. | Regel |
|---|---|
| R1 | Höchstens **2 nutzbare Schlüssel** (aktiv oder läuft ab) je Dienstkonto. Annahme; Begründung: zwei genügen für jede Überlappung; mehrere unabhängige Anwendungen erhalten je ein eigenes Dienstkonto (eigener Widerruf, eigene Scopes, Least Privilege). |
| R2 | Ein dritter nutzbarer Schlüssel wird mit 409 `CONFLICT` abgelehnt (Meldung: «Dieses Dienstkonto hat bereits zwei gültige Schlüssel. Widerrufen Sie zuerst einen davon.»). Widerrufene und abgelaufene Schlüssel zählen nicht. |
| R3 | Die Prüfung von R1 und das Einfügen laufen in einer Transaktion mit Sperre auf der Zeile des Dienstkontos (PostgreSQL `SELECT … FOR UPDATE` auf `service_accounts`; Demo D1 mit SQLite: `BEGIN IMMEDIATE`). Zwei parallele Erstellungen können das Limit so nicht überschreiten. |
| R4 | Überlappungsfrist der geführten Rotation: Standard **24 Stunden**, zulässig 1 bis 168 Stunden. Annahme; Begründung: 24 Stunden decken eine gestaffelte Auslieferung an einem Arbeitstag ab; 168 Stunden (7 Tage) entsprechen der Obergrenze, die ein grosser Zahlungsanbieter für seine Kulanzfrist beim Rotieren nennt [Q1]. Wer mehr braucht, rotiert manuell. |
| R5 | `retire_at = min(now() + overlap_hours, expires_at des alten Schlüssels)`. Eine Rotation verlängert den alten Schlüssel nie. |
| R6 | `rotates_key_id` muss zu demselben Dienstkonto gehören und nutzbar sein; ein Schlüssel mit gesetztem `retire_at` kann nicht erneut rotiert werden (409). Fremdes oder unbekanntes `rotates_key_id`: 404 ohne Unterscheidung. |
| R7 | Während der Überlappung sind beide Schlüssel gleichwertig gültig; keine Anfrage scheitert wegen der Rotation. Der neue Schlüssel ist ab der Antwort 201 nutzbar (Commit vor Antwort). |
| R8 | Verdacht auf Abfluss: nicht rotieren, sondern sofort widerrufen (W1) und danach neu erstellen. Die Oberfläche bietet bei «Rotieren» die Überlappung 0 nicht an, sondern verweist auf «Widerrufen» [Q2: Rotation «immediately upon suspected compromise»]. |
| R9 | Der neue Schlüssel erhält immer die aktuelle Pepper-Version (Format-Dokument RO1); Rotation des Schlüssels und Rotation des Peppers sind unabhängig. |

Grenzfall zu R1 und R5: Hat ein Dienstkonto zwei nutzbare Schlüssel, ist eine geführte Rotation erst nach dem Widerruf eines davon möglich. Das ist gewollt; die Oberfläche nennt diesen Schritt.

## 6. Widerruf

| Nr. | Regel |
|---|---|
| W1 | Widerruf über `DELETE /api/v1/keys/{key_id}` (Sitzung, CSRF, `keys:manage`), idempotent, ohne `If-Match` (API-ABW-28). Erneuter Widerruf: 204, `revoked_at` bleibt der erste Zeitpunkt, kein zweites Audit-Ereignis. |
| W2 | Die Antwort 204 wird erst nach dem Commit von `revoked_at` und `revoked_by` gesendet. Im Demo D1 gehört das Admin-Ereignis `api_key.revoked` zum selben Commit (Abschnitt 10). |
| W3 | **Messbare Vorgabe:** Jede Anfrage mit dem widerrufenen Schlüssel, deren Authentisierung (Format-Dokument P07) nach dem Empfang der Antwort 204 beginnt, wird auf **jeder** Gateway-Instanz mit 401 abgelehnt. Zielwert: Zeit bis zur Ablehnung = 0 (die nächste Anfrage), Toleranz 0 Fehlannahmen. Harte Obergrenze für jede künftige Architektur: 1 Sekunde nach 204; eine Lösung mit Verzögerung > 0 braucht einen ADR. |
| W4 | **Caches:** Kein Zwischenspeicher für Schlüssel, Digests oder Prüfergebnisse, weder im Prozess noch in Redis/Valkey noch in einem Reverse Proxy (Format-Dokument P14). Der Lookup liest immer vom Primärsystem der Datenbank, nie von einer Lesereplik. Wird je ein Cache eingeführt, muss er W3 einhalten (aktive Invalidierung vor 204, sonst kein Cache). |
| W5 | Laufende Anfragen, deren Authentisierung vor dem Commit abgeschlossen war, werden nicht abgebrochen; sie enden spätestens mit dem Gesamt-Timeout der Data Plane. Annahme; Begründung: Ein Abbruch mitten im Provideraufruf verhindert den Versand nicht mehr und erzeugt nur unklare Zustände. Die Restdauer ist im Incident-Runbook zu nennen. |
| W6 | Ist das Sperr- und Löschjournal (Abschnitt 7) nicht erreichbar, wird trotzdem widerrufen und 204 gesendet; der Eintrag wird über eine Ausgangs-Warteschlange nachgeholt, ein Alarm «Journal nicht synchron» wird ausgelöst. Begründung: Ein Notfallwiderruf darf nie an einem Nebensystem scheitern. |
| W7 | Wirkung auf die Pepper-Rotation: Widerrufene Schlüssel zählen bei RO4 nicht mehr als Nutzer einer Pepper-Version. |
| W8 | Antwort an den Client des widerrufenen Schlüssels: einheitliche 401 ohne Grund (Format-Dokument 4.2). Der interne Grund `revoked` steht nur im Sicherheitsereignis. |

## 7. Backup und Restore (GAP-DATA-08)

Problem: Ein Restore auf einen früheren Stand macht ohne Gegenmassnahme widerrufene Schlüssel wieder nutzbar; das widerspricht §04 «sofortiger Widerruf» (T12-Entwurf, N11 und Ä2).

| Nr. | Regel |
|---|---|
| B1 | Jeder Widerruf und jedes Setzen von `retire_at` erzeugt einen Eintrag im Sperr- und Löschjournal ausserhalb der Datenbank (GAP-DATA-08, Ticket DB-18). Inhalt: Zeitpunkt, `tenant_id`, Objektart `api_key`, `api_key_id`, Feld (`revoked_at` oder `retire_at`), Wert. Kein Schlüsselmaterial, keine Namen. |
| B2 | Restore-Reihenfolge (Runbook RB-05): Datenbank zurückspielen → Journal einlesen und alle Einträge mit Zeitpunkt nach dem Backup-Zeitpunkt anwenden → erst dann `/health/ready` bereit. Bis dahin ist keine Anfrage möglich (fail closed). |
| B3 | Widerrufene Schlüssel bleiben nach dem Restore widerrufen. Für jeden angewandten Eintrag entsteht `api_key.revocation_reapplied` (Abschnitt 8). |
| B4 | Ist das Journal nicht lesbar oder unvollständig (Lücke in der Folgenummer), wird der Dienst nicht freigegeben. Notweg nach Freigabe durch den Security Engineer: alle Schlüssel der betroffenen Mandanten widerrufen und neu ausstellen. |
| B5 | Schlüssel, die nach dem Backup-Zeitpunkt erstellt wurden, fehlen in der Datenbank und ergeben 401. Das ist fail closed und gewollt. Ihre IDs lassen sich aus dem Audit-Export (getrennter Speicher, ADR-006) bestimmen; die betroffenen Mandanten werden informiert. |
| B6 | Abgelaufene Schlüssel bleiben abgelaufen, weil der Zustand aus der aktuellen Datenbankzeit abgeleitet wird (Z3). |
| B7 | Wurde eine Pepper-Version nach dem Backup-Zeitpunkt entfernt, ergeben Schlüssel mit dieser Version 401 (`pepper_retired`, RO6); der Restore stellt keinen Pepper wieder her (Pepper liegt nicht im Backup, PE2). |

## 8. Audit-Ereignisse in `admin_events`

Grundlage: §04 Allowlist (request_id, tenant_id, pseudonymer actor_id, Zeit, action, route, status) und §05 Spalten `tenant_id, id, actor_ref, action, resource_id, safe_metadata, created_at`. `resource_id` ist immer die `api_key_id` (UUID). `actor_ref` ist die pseudonyme Mitgliedschafts-ID oder ein Systembezeichner (`system:restore`, `system:expiry`).

| Ereignis (`action`) | Auslöser | actor_ref | Erlaubte Felder in `safe_metadata` |
|---|---|---|---|
| `api_key.created` | E1 erfolgreich | Mitgliedschaft | `request_id`, `service_account_id`, `expires_at`, `lifetime_days`, `rotates_key_id` (nur geführt), `key_prefix` |
| `api_key.rotation_started` | geführte Rotation (ÄV-LZ-01) | Mitgliedschaft | `request_id`, `service_account_id`, `new_key_id`, `retire_at`, `overlap_hours`, `key_prefix` |
| `api_key.revoked` | W1, erster Widerruf; Z4 | Mitgliedschaft oder System | `request_id`, `service_account_id`, `reason` ∈ {`manual`, `suspected_compromise`, `service_account_removed`, `tenant_offboarding`, `restore_fallback`}, `state_before` ∈ {`active`, `expiring`, `expired`}, `key_prefix` |
| `api_key.revocation_reapplied` | B3 | `system:restore` | `restore_run_id`, `journal_seq`, `original_revoked_at` |
| `api_key.expired` | täglicher Wartungslauf, informativ, höchstens 24 h nach `effective_end` | `system:expiry` | `service_account_id`, `effective_end`, `ended_by` ∈ {`expires_at`, `retire_at`} |

Regeln:

1. Verboten in allen Feldern: Klartext, Zufallsteil, Prüfsumme, Digest (in jeder Kodierung), Pepper oder Pepper-Wert, IP-Adresse, User-Agent, Header, freie Texte (auch der Name des Dienstkontos, weil Mandanten dort Personennamen eintragen können).
2. `safe_metadata` wird gegen ein Schema je `action` mit `additionalProperties: false` geprüft; ein unbekanntes Feld verhindert das Schreiben und bricht die Mutation ab (fail closed). Ausnahme W6 gilt nur für das Journal, nicht für das Audit: Ist das Audit nicht schreibbar, wird der Widerruf trotzdem ausgeführt und ein Alarm ausgelöst. Annahme; Begründung: Widerruf ist eine Schutzhandlung; die Rekonstruktion erfolgt aus dem Journal.
3. `api_key.expired` beeinflusst die Gültigkeit nicht; fällt der Lauf aus, endet der Schlüssel trotzdem (Z3).
4. Nicht in `admin_events`: erfolgreiche und abgelehnte Authentisierungen (Sicherheitsereignis bzw. `request_events`), das Lesen der Schlüsselliste, abgelehnte Erstellungen (409, 403).
5. `key_prefix` (8 Zeichen, öffentlich) ist in der §04-Allowlist nicht ausdrücklich genannt; er wird nach Format-Dokument G2 zugelassen, damit Kunden ein Ereignis ihrem Schlüssel zuordnen können (ÄV-LZ-03).

## 9. Testmatrix (Bezug T06 und T12)

Alle Schlüssel entstehen zur Laufzeit; «kein Provideraufruf» wird am Fake Provider gezählt. Zeitabhängige Fälle laufen mit einer steuerbaren Datenbankuhr. Fälle zu Format und Prüfung (AK-T01 bis AK-T25) stehen im Format-Dokument.

| ID | Fall | Erwartung | Regel | Spec |
|---|---|---|---|---|
| LZ-T01 | Erstellen mit `expires_in_days` 90 | 201, `secret` einmal, `Cache-Control: no-store`; Zustand aktiv | E2, E3 | T06 |
| LZ-T02 | Liste und Einzelabruf nach LZ-T01 | kein `secret`, kein Digest; nur Anzeigeform | E3 | T06, T12 K1 |
| LZ-T03 | `expires_in_days` fehlt, 0, 366 | 400 `INVALID_REQUEST` | E2, A1 | T06 |
| LZ-T04 | Laufzeit 10 Tage | Zustand läuft ab direkt nach Erstellung | A4 | – |
| LZ-T05 | Uhr auf `expires_at − 14 d`, `− 1 s`, `= expires_at` | läuft ab / läuft ab, 200 / abgelaufen, 401 | A4, Z3 | T06 |
| LZ-T06 | dritter nutzbarer Schlüssel | 409 `CONFLICT`; Anzahl bleibt 2 | R1, R2 | – |
| LZ-T07 | 20 parallele Erstellungen auf Dienstkonto ohne Schlüssel | genau 2 × 201, 18 × 409 | R3 | – |
| LZ-T08 | geführte Rotation, `overlap_hours` 24 | neuer Schlüssel 201; alter läuft ab mit `retire_at` = jetzt + 24 h | R4, R5 | T12 K1 |
| LZ-T09 | **parallele Anfragen während Rotation:** 4 Clients senden je 50 Anfragen, 2 mit altem, 2 mit neuem Schlüssel, über alle Instanzen, Rotation startet mitten im Lauf | alle 200; keine 401 bis `retire_at` | R7 | T12 |
| LZ-T10 | Uhr auf `retire_at` und `retire_at − 1 s` | 401 bzw. 200 für den alten Schlüssel; neuer 200 | R5, Z3 | T06, T12 |
| LZ-T11 | Rotation mit `overlap_hours` 0, 169; alter Schlüssel läuft in 2 h ab | 400; 400; bei 24 h wird `retire_at` = `expires_at` | R4, R5 | – |
| LZ-T12 | `rotates_key_id` von fremdem Mandant, anderem Dienstkonto, widerrufenem Schlüssel, bereits rotiertem Schlüssel | 404, 404, 409, 409; kein neuer Schlüssel | R6 | T05 |
| LZ-T13 | Widerruf, danach sofort eine Anfrage je Instanz | erste Anfrage nach 204 auf jeder Instanz 401, Fake Provider 0 | W2, W3 | T06, T12 K3 |
| LZ-T14 | **parallele Anfragen während Widerruf:** Dauerlast 10 parallele Clients mit dem Schlüssel über alle Instanzen; Zeitstempel je Anfrage (Start der Authentisierung) und Empfangszeit der 204 | alle Anfragen mit Start nach 204: 401 (0 Ausnahmen); davor begonnene dürfen 200 sein; Fake Provider erhält nach 204 keine neu authentisierte Anfrage | W3, W5 | T12 K4 |
| LZ-T15 | Widerruf zweimal, parallel zweimal | jeweils 204; `revoked_at` unverändert; genau ein `api_key.revoked` | W1 | T06 |
| LZ-T16 | Widerruf eines Schlüssels in Überlappung (läuft ab) und eines abgelaufenen | 204; Zustand widerrufen; `state_before` `expiring` bzw. `expired` | Übergänge | – |
| LZ-T17 | Prüfung auf Caches: Instanz mit warmem Prozess, danach Widerruf über andere Instanz | 401 auf der warmen Instanz bei der nächsten Anfrage | W4 | T12 K4 |
| LZ-T18 | Journal nicht erreichbar beim Widerruf | 204, Schlüssel ergibt 401, Alarm ausgelöst, Eintrag nach Wiederkehr vorhanden | W6 | T12 |
| LZ-T19 | Backup, danach Widerruf von S1 und Erstellung von S2, Restore | vor Journal-Abgleich nicht bereit; danach S1 401 mit `api_key.revocation_reapplied`, S2 401 | B2, B3, B5 | T12 N11, D7 |
| LZ-T20 | Restore mit fehlendem oder lückenhaftem Journal | `/health/ready` nicht bereit, keine Anfrage verarbeitet | B4 | T12 |
| LZ-T21 | Dienstkonto deaktiviert / gelöscht | 401 `principal_inactive`, Zustand unverändert / alle Schlüssel widerrufen mit Grund `service_account_removed` | Z4 | T06 |
| LZ-T22 | Kanarienschlüssel aus LZ-T01, LZ-T08, LZ-T13, LZ-T19 in Logs, Traces, `admin_events`, Journal, Backup suchen | kein Treffer für Klartext, Zufallsteil, Digest | E4, Abschnitt 8 Regel 1 | T08, T12 K5 |
| LZ-T23 | `admin_events` nach LZ-T01, LZ-T08, LZ-T13 | je ein Ereignis mit genau den erlaubten Feldern; Schema-Verletzung (Testhook mit Zusatzfeld) bricht Erstellung ab | Abschnitt 8 | T12 K6 |
| LZ-T24 | Erstellen oder Widerrufen mit API-Schlüssel statt Sitzung | 401 bzw. 403; nichts geändert | E1, API-ABW-05 | T06 |
| LZ-T25 | Oberfläche: Dialog schliessen, Seite neu laden, Browser-Speicher prüfen | Schlüssel nicht mehr sichtbar; kein Treffer in `localStorage`, `sessionStorage`, URL | E5 | T08 |

## 10. Demo-Schnitt D1

| Thema | D1 | Später |
|---|---|---|
| Erstellen, einmalige Anzeige, Widerruf | ja (E1 bis E6, W1 bis W4) | – |
| Zustände aktiv, läuft ab, abgelaufen, widerrufen | ja, abgeleitet aus SQLite | – |
| Rotation | nur manuell, Limit R1 | geführte Rotation (ÄV-LZ-01) |
| Journal, Restore-Abgleich | nein (kein Backup im Demo) | MVP (B1 bis B7) |
| Audit | `api_key.created`, `api_key.revoked` | übrige Ereignisse |
| Audit nicht schreibbar | Schlüssel und Widerruf werden nur zusammen mit ihrem Ereignis gespeichert (eine Transaktion, INV-35). Sonst antwortet die API mit 503: Ein neuer Schlüssel wird weder gespeichert noch angezeigt, ein widerrufener bleibt gültig. Das ist Variante B von OP-LZ-06; D1 hat kein Journal, aus dem sich ein Widerruf ohne Ereignis rekonstruieren liesse | Widerruf gemäss Entscheid OP-LZ-06 (Abschnitt 8 Regel 2) |
| Erneuter Widerruf | W1 gilt: 204, kein zweites `api_key.revoked`; `revoked_at` und `revoked_by` bleiben beim ersten Widerruf. Ob ein Aufruf den Schlüssel geändert hat, meldet der Store in derselben Schreibtransaktion (`ApiKeyStore.revoke_once`); ohne Änderung wird die Transaktion ohne Ereignis zurückgerollt, und die API antwortet mit 204 (`AdminChange.unchanged`). Passt die gemeldete Zeilenzahl nicht zum gelesenen Stand des Schlüssels, oder ist im selben Block ein Store-Aufruf gescheitert, antwortet sie mit 503 statt 204 (fail closed, `Rollback`). Zwei gleichzeitige Widerrufe schreiben genau ein Ereignis. LZ-T15 ist damit als Code-Test abgedeckt (`tests/integration/store/test_admin_change_atomicity.py`), als Testfall unter `docs/quality` noch nicht beschrieben | – |

## 11. Änderungsvorschläge

| ID | Gegenstand | Vorschlag | Begründung |
|---|---|---|---|
| ÄV-LZ-01 | §05 `api_keys`, §06 `POST …/keys`, OpenAPI | Spalte `retire_at timestamptz NULL` (einmal setzbar, `retire_at <= expires_at`); optionale Felder `rotates_key_id` und `overlap_hours` (1 bis 168) in `ApiKeyCreateRequest`; Ereignis `api_key.rotation_started` | §07 verlangt «Rotieren» als eigene Aktion; ohne Feld müsste `expires_at` geändert werden, was der Trigger verbietet; schliesst GAP-RA-29 |
| ÄV-LZ-02 | §05 Retention | Nach Restore werden neben Löschaufträgen auch Widerrufe und `retire_at` aus dem Journal erneut angewandt | deckt sich mit T12-Ä2 und GAP-DATA-08 |
| ÄV-LZ-03 | §04 Allowlist | `key_prefix` (öffentliche Schlüssel-ID) als zulässiges Audit-Feld aufnehmen | Zuordnung durch Kunden; konsistent mit Format-Dokument G2 und ÄV-AK-04 |
| ÄV-LZ-04 | §05 `api_keys` | Ablauf als Pflicht (`expires_at NOT NULL`) in die Spezifikation übernehmen | GAP-DATA-17, Abschnitt 4; zusammen mit ÄV-AK-03 |

## 12. Quellen (Abruf 15.12.2026)

- [Q1] Stripe Docs, «API keys», Abschnitt «Rotate an API key»: «both the old and new keys work for up to 7 days»; einmalige Anzeige im Live-Modus. https://docs.stripe.com/keys
- [Q2] OWASP Cheat Sheet Series, «Secrets Management Cheat Sheet», Abschnitte 2.4 und 2.7: Rotation nach Risiko statt Kalender, «explicit validity bounds», sofortiger Widerruf bei Verdacht. https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html
- UNVERIFIZIERT (Modellwissen): Lesereplikate von PostgreSQL können dem Primärsystem hinterherlaufen; deshalb W4 «Lookup nie von einer Lesereplik».

## 13. Auswirkungen auf das Backlog

- IAM-01 (T06): Zustandsableitung, E1 bis E6, R1 bis R3, W1 bis W4; Fälle LZ-T01 bis LZ-T17, LZ-T21 bis LZ-T25.
- OPS-01 (T12): Journal-Einträge B1, Restore-Abgleich B2 bis B5 in RB-05; LZ-T18 bis LZ-T20; Incident-Runbook mit W5.
- DB-18: Journal für `api_key` inklusive `retire_at`; DB-01: Spalte `retire_at` und Trigger (ÄV-LZ-01).
- API-12: OpenAPI-Erweiterung nach ÄV-LZ-01, 409 bei R2.
- UX: Dialog nach E5, Anzeige der Zustände, Rotationsdialog mit Überlappung und Verweis auf Widerruf (R8).

## Offene Punkte

| ID | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-LZ-01 | Höchstzahl nutzbarer Schlüssel je Dienstkonto | A: 2. B: 3. C: konfigurierbar je Mandant | A; mehrere Anwendungen über mehrere Dienstkonten |
| OP-LZ-02 | Standard- und Höchstlaufzeit | A: 90 / 365 Tage. B: 30 / 90 Tage | A für den Pilot, nach Pilot prüfen |
| OP-LZ-03 | Benachrichtigung bei «läuft ab» | A: nur Anzeige. B: zusätzlich E-Mail an Inhaber | A im MVP; B mit dem Benachrichtigungskonzept |
| OP-LZ-04 | Mandantenspezifische Höchstlaufzeit (A7) | jetzt oder später | später |
| OP-LZ-05 | Geführte Rotation im MVP (ÄV-LZ-01) | A: ja. B: nur manuell | A; §07 nennt «Rotieren» als eigene Aktion |
| OP-LZ-06 | Verhalten bei nicht schreibbarem Audit während Widerruf (Abschnitt 8 Regel 2) | A: Widerruf trotzdem, Alarm. B: Widerruf ablehnen | A; mit ADR-006 abstimmen, weil §04 sonst fail closed bei Auditfehlern verlangt |
