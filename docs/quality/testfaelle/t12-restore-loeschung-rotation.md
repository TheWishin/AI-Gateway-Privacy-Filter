# Testentwurf T12: Backup-Restore, Tenant-Löschung, Schlüsselrotation

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §10 (T12), §04 Auth und Schlüssel, §05 Tenant Enforcement und Retention, §08 Ziele und Release Gate, §11 OPS-01

Grundlage ist `docs/quality/teststrategie.md` (Teststufen L1 bis L8, Fake Provider Abschnitt 6.1, Canary-Verfahren Abschnitt 7, Steckbrief T12). Diese Inhalte werden hier nicht wiederholt. Dieses Dokument beschreibt, wie T12 umgesetzt und protokolliert wird.

## 1. Zweck und abgedeckte Anforderung

Master v0.2 §10 verlangt für T12 einen «dokumentierten erfolgreichen Test». Abgenommen wird also ein Protokoll, nicht nur ein grüner Testlauf. T12 besteht aus drei getrennten Übungen:

| Übung | Aussage der Spezifikation | Quelle |
|---|---|---|
| Ü1 Restore | Verschlüsseltes Backup lässt sich in eine leere Umgebung zurückspielen; RPO ≤ 24 h, RTO ≤ 4 h für persistente Metadaten; Restore-Protokoll ist Teil des Release Gate | §05 Retention, §08 Ziele, §08 Release Gate |
| Ü2 Tenant-Löschung | Deletion Job für Offboarding; Restore mit erneuter Anwendung von Löschaufträgen; kein tenantübergreifender Datenverlust | §05 Retention, §05 Tenant Enforcement |
| Ü3 Rotation | Rotation und sofortiger Widerruf von API-Keys; nur Präfix und HMAC-Digest persistiert; Provider-Secrets im Secret Store, rotierbar | §04 Auth und Schlüssel, §04 Secret Exposure, §01 P01 |

Nicht Gegenstand: Canary-Suche in allen Senken (T08), Matrix widerrufener und abgelaufener Schlüssel (T06), Cross-Tenant-Zugriffe je Route (T05). T12 nutzt deren Hilfsmittel, ersetzt sie aber nicht.

## 2. Testebene und Automatisierungsgrad

| Übung | Ebene | Automatisierung | Ausführung |
|---|---|---|---|
| Ü1 Restore | L8 (Betriebsnachweis) | Ablauf und Messung automatisiert; Freigabe des Protokolls durch Rolle Betrieb | nächtlich in ephemerer Umgebung; auf Staging für den Release Candidate; Zielumgebung vor Pilot |
| Ü2 Löschung | L4 (Integration, echte PostgreSQL mit RLS) und L8 (zusammen mit Restore) | L4 vollständig automatisiert; L8 wie Ü1 | L4 im Pull Request ab Sprint S5; L8 wie Ü1 |
| Ü3 Rotation | L4 und L8 | L4 vollständig automatisiert; Rotation in der Zielumgebung nach Runbook mit Protokoll | L4 im Pull Request; L8 vor Release (OPS-067) |

Regeln für alle drei Übungen:

1. Der Beweis «kein Provideraufruf» wird am Fake Provider geführt (Verbindungs- und Request-Zähler), nicht am inneren Zustand des Gateways.
2. Jede Übung startet mit zurückgesetzten Zählern des Fake Providers und einem neuen Canary-Register.
3. Ein Lauf ohne gefundene Kontrollprobe (Abschnitt 5) ist ungültig. Er zählt weder als bestanden noch als nicht bestanden und wird wiederholt.
4. Protokolle enthalten nur Metadaten: Zeitstempel, Zeilenzahlen, Statuscodes, Ja/Nein-Befunde. Keine Schlüssel, keine Secrets, keine Prompt- oder Antworttexte.

## 3. Vorbedingungen

| Nr. | Vorbedingung |
|---|---|
| V1 | Zwei getrennte Umgebungen: Quelle (mit Daten) und Ziel (leer: keine Datenbank, keine Zählerstände, keine Secrets ausser dem Zugang zum Backup-Schlüssel). |
| V2 | Backup-Verfahren der Zielarchitektur ist aktiv und verschlüsselt; der Restore läuft ausschliesslich über das Runbook Restore (RB-05 der Infrastrukturplanung). |
| V3 | Fake Provider als eigener Prozess mit Steuer-API; keine echte Providerroute konfiguriert. |
| V4 | Test-IdP und Test-Secret-Store; alle Secrets sind synthetisch und werden zur Laufzeit aus `text_parts` verkettet. |
| V5 | Migrationen eingespielt; App-Rollen sind weder Owner noch `BYPASSRLS`. |
| V6 | Uhren von Quelle, Ziel und Testläufer sind synchron (Abweichung unter 1 s), weil RPO und RTO aus Zeitstempeln berechnet werden. |
| V7 | Auslöser für den Deletion Job ist verfügbar. Annahme: Master v0.2 §06 enthält dafür keinen Endpunkt (GAP-RA-12); bis zur Klärung startet der Test den Job über den internen Betriebsweg. |

## 4. Synthetische Testdaten

Fixture: `docs/quality/testfaelle/fixtures/t12-restore-loeschung-rotation.jsonl` (27 Zeilen: 9 Ausgangsdaten, je 6 Fälle pro Übung).

| Element | Inhalt |
|---|---|
| Mandant A (`t12-alpha`) | bleibt bestehen; Träger der Rotation; Kontrollgruppe der Löschung |
| Mandant B (`t12-beta`) | wird gelöscht; darf nach Restore eines älteren Backups nicht wieder erscheinen |
| Mandant C (`t12-gamma`) | zweite Kontrollgruppe; Legal Hold (Annahme, siehe Offene Punkte) |
| Zeilenbestand | je Mandant mindestens eine Zeile in jeder Tabelle mit `tenant_id`; `request_events` entstehen durch echte Anfragen über den Fake Provider |
| Zeitmarken | fünf `admin_events` mit `action = t12.marker` und fortlaufender Nummer im Abstand von 60 s: Marken 1 bis 3 vor dem Backup, 4 und 5 danach |
| Provider-Secret alt / neu | zwei synthetische Werte, nur als `text_parts` |
| API-Keys | entstehen zur Laufzeit über die API; die Fixture enthält keinen Schlüsselwert |

Alle E-Mail-Adressen liegen unter `example.test`. Die Fixture enthält keine realen Namen, Kennungen oder Schlüssel.

## 5. Testhilfen

| Hilfe | Verwendung in T12 |
|---|---|
| Fake Provider | Zähler für Verbindungen und Requests je Übung; Aufzeichnung der Header für den Vergleich des Provider-Secrets (Ü3). Das Protokoll hält nur das Vergleichsergebnis fest. |
| Kanarien-Zeichenkette Klasse S | Vor dem Backup läuft Verkehr mit einer E-Mail-Kanarie (`cnry-s-t12bkp01-<nonce>@example.test`). Sie darf weder im entschlüsselten Backup noch in der wiederhergestellten Datenbank stehen, auch nicht als SHA-256-, SHA-1- oder MD5-Wert. |
| Kanarien-Zeichenkette Klasse K | Die zur Laufzeit erzeugten API-Keys und beide Provider-Secrets sind im Canary-Register eingetragen; gesucht wird in Datenbank, Logs, Backup und API-Antworten. |
| Kontrollprobe | Eine Kontroll-Kanarie (`cnry-ctl-…`, keiner Canary-Klasse zugeordnet) wird gezielt in eine Testtabelle geschrieben und muss im Backup gefunden werden. Sonst ist der Scan wertlos. Ihr Fund zählt nicht als Treffer der Klasse S oder K. |
| Zeilen-Fingerabdruck | Je Tabelle mit `tenant_id` und je Mandant: Zeilenzahl und Prüfsumme über die sortierten Primärschlüssel und Änderungszeitpunkte. Vergleich vor und nach dem Löschlauf. Keine Inhalte im Protokoll. |
| Katalogprüfung | Abfrage von `pg_class.relrowsecurity` und `relforcerowsecurity` für alle Tabellen mit Spalte `tenant_id`, Vergleich der RLS-Policies (`pg_policies`) mit der Quelle sowie Abfrage von `pg_roles.rolbypassrls` und Tabellen-Ownern für die App-Rollen. Ein Restore mit geänderter Eigentümerschaft macht sonst unbemerkt eine App-Rolle zum Owner. |
| Backup-Manipulator | Kopiert das Backup-Artefakt und verändert die Kopie (Bytes kippen, abschneiden). Das Original bleibt unverändert. |
| Zeitmesser | Schreibt die Zeitpunkte t0 bis t4 (Abschnitt 6.1) in das Protokoll. |

## 6. Übung 1: Restore in leere Umgebung

### 6.1 Messgrössen

| Zeitpunkt | Bedeutung |
|---|---|
| t_m | Zeitstempel der höchsten nach dem Restore vorhandenen Zeitmarke |
| t0 | Störungserklärung: Testläufer erklärt die Quelle für verloren |
| t1 | Start des Runbooks Restore |
| t2 | Datenbank wiederhergestellt, Dienst noch gesperrt |
| t3 | Löschaufträge angewandt, Katalogprüfung bestanden |
| t4 | Smoke-Test bestanden, Freigabe |

- RTO gemessen = t4 − t0. Abnahme: ≤ 4 h.
- RPO gemessen = t0 − t_m. Abnahme: ≤ 24 h.
- Definition übernommen aus Messvorschrift M-04 des Anforderungskatalogs (Teil B).

Annahme: In der nächtlichen Übung wird das Backup unmittelbar vor der Störung ausgelöst. Der dort gemessene RPO belegt nur, dass die Messung funktioniert. Der Nachweis RPO ≤ 24 h für die Zielumgebung verlangt zusätzlich das konfigurierte Backup-Intervall und ein regulär (nicht für den Test) erzeugtes Backup. Beides wird im Protokoll ausgewiesen.

### 6.2 Schritte

| Nr. | Gegeben | Wenn | Dann |
|---|---|---|---|
| R1 | Mandanten A, B, C mit Zeilenbestand; Kanarien-Verkehr ist gelaufen; Zeitmarken 1 bis 3 geschrieben | das reguläre Backup-Verfahren läuft | ein verschlüsseltes Artefakt liegt im Backup-Speicher; Zeilen-Fingerabdruck der Quelle ist festgehalten |
| R2 | Backup aus R1 | Zeitmarken 4 und 5 geschrieben, danach t0 erklärt | Quelle wird gestoppt; t0 im Protokoll |
| R3 | leere Zielumgebung (V1) | Runbook Restore wird ausgeführt | Datenbank ist wiederhergestellt; Data Plane antwortet bis zur Freigabe nicht mit 200; t1 und t2 im Protokoll |
| R4 | wiederhergestellte Datenbank | Löschaufträge werden erneut angewandt | Schritt meldet Anzahl angewandter Aufträge (hier 0, weil keine vorlagen); t3 im Protokoll |
| R5 | Stand nach R4 | Katalogprüfung läuft | alle Tabellen mit `tenant_id`: RLS `ENABLE` und `FORCE`, RLS-Policies identisch mit der Quelle; App-Rollen weder Owner noch `BYPASSRLS`; Audit-Schreibrolle ohne UPDATE/DELETE; Abfrage ohne Tenant-Kontext liefert 0 Zeilen |
| R6 | Stand nach R5 | Fingerabdruck und Zeitmarken werden verglichen | Zeilenzahlen und Prüfsummen entsprechen der Quelle zum Backup-Zeitpunkt; höchste Zeitmarke ist 3; t_m im Protokoll |
| R7 | Stand nach R6 | Smoke-Test: Anfrage von A über die API mit zulässigem Text | 200; genau ein Request am Fake Provider; neues `request_event` für A; t4 im Protokoll |
| R8 | entschlüsselte Kopie des Backups | Canary-Scan | Kontrollprobe gefunden; keine Treffer für Klasse S und K, auch nicht als Hash |

### 6.3 Erwartetes Ergebnis

Restore abgeschlossen, RTO und RPO innerhalb der Grenzwerte, RLS-Zustand unverändert, Smoke-Test bestanden, Backup ohne Rohwerte. Jeder nicht erfüllte Punkt ist ein Fehlschlag der Übung.

## 7. Übung 2: Tenant-Löschung und Restore eines älteren Backups

### 7.1 Schritte

| Nr. | Gegeben | Wenn | Dann |
|---|---|---|---|
| D1 | Mandanten A, B, C; Backup BK-1 enthält B vollständig; Fingerabdruck von A und C festgehalten | Deletion Job mit Scope Offboarding für B wird ausgelöst | Zugang von B ist sofort widerrufen: API-Key von B ergibt 401, kein Request am Fake Provider (§05: Widerruf sofort, Löschung gemäss Vertrag) |
| D2 | laufender Job | Job endet | `deletion_jobs.status` ist abgeschlossen, `completed_at` gesetzt; Zeilenzählung für B über alle Tabellen mit `tenant_id` ergibt 0 (Ausnahme siehe Offene Punkte Nr. 2) |
| D3 | Stand nach D2 | Fingerabdruck von A und C wird erneut berechnet | Zeilenzahl und Prüfsumme je Tabelle sind identisch mit dem Stand vor D1 |
| D4 | Stand nach D2 | A sendet eine Anfrage | 200; genau ein Request am Fake Provider |
| D5 | Stand nach D2 | Mitglied von B meldet sich an; Mitglied von A fragt eine frühere Ressourcen-ID von B ab | keine Mitgliedschaft für B; 404 NOT_FOUND für A |
| D6 | Backup BK-1 (älter als die Löschung) und leere Zielumgebung | Runbook Restore inklusive erneuter Anwendung der Löschaufträge | vor der Freigabe: Zeilenzählung für B ergibt 0; Schritt meldet 1 angewandten Auftrag |
| D7 | Stand nach D6, Dienst freigegeben | früherer API-Key von B wird verwendet | 401; kein Request am Fake Provider |
| D8 | Stand nach D6 | Katalogprüfung und Fingerabdruck A und C | RLS `ENABLE` und `FORCE`; A und C entsprechen dem Stand von BK-1 |
| D9 | abgeschlossener Job | Bestätigung wird erzeugt | Löschbestätigung mit Job-ID, Scope, Zeitpunkten und Zeilenzahlen je Tabelle liegt vor; keine Inhalte |

### 7.2 Erwartetes Ergebnis

B ist nach dem Löschlauf und nach dem Restore des älteren Backups entfernt, bevor der Dienst öffnet. A und C sind zeilengleich. Die Bestätigung ist dokumentiert.

Annahme: Damit D6 erfüllbar ist, muss die Information über den Löschauftrag den Restore überleben. `deletion_jobs` liegt in derselben Datenbank und fehlt in einem älteren Backup. Der Datenmodell-Entwurf schlägt dafür ein Sperr- und Löschjournal ausserhalb der Datenbank vor (GAP-DATA-08). Der Test prüft das beobachtbare Verhalten und setzt keine bestimmte Lösung voraus.

## 8. Übung 3: Rotation von API-Key und Provider-Secret

### 8.1 Schritte API-Key

| Nr. | Gegeben | Wenn | Dann |
|---|---|---|---|
| K1 | Servicekonto von A mit Schlüssel S_alt (zur Laufzeit erzeugt); Anfrage mit S_alt ergibt 200 | `POST /api/v1/service-accounts/{id}/keys` mit Scope `keys:manage` | neuer Schlüssel S_neu wird genau einmal zurückgegeben; spätere Antworten enthalten ihn nicht |
| K2 | S_alt und S_neu bestehen | Anfrage mit S_neu | 200; ein Request am Fake Provider |
| K3 | Zähler des Fake Providers zurückgesetzt | `DELETE /api/v1/keys/{id}` für S_alt, danach sofort eine Anfrage mit S_alt | 401 UNAUTHENTICATED beim ersten Request nach dem Widerruf; Zähler des Fake Providers bleibt 0; Fehlerantwort folgt dem Fehlervertrag |
| K4 | Stand nach K3 | zehn parallele Anfragen mit S_alt über alle Gateway-Prozesse | zehnmal 401; Zähler bleibt 0 (kein Prozess hält den Schlüssel in einem Cache gültig) |
| K5 | Stand nach K3 | Zeile in `api_keys` und alle Senken werden geprüft | gespeichert sind Präfix und Digest; `revoked_at` gesetzt; weder S_alt noch S_neu in Datenbank, Logs oder Backup |
| K6 | Stand nach K3 | Audit wird gelesen | je ein `admin_event` für Ausstellung und Widerruf, ohne Schlüsselmaterial |

### 8.2 Schritte Provider-Secret

| Nr. | Gegeben | Wenn | Dann |
|---|---|---|---|
| P1 | Provider-Konfiguration von A verweist auf `secret_ref`; Secret-Store hält P_alt; Anfrage ergibt 200 und der Fake Provider hat P_alt empfangen | P_neu wird über den vorgesehenen Schreibweg hinterlegt (Secret write-only) | Antwort enthält kein Secret; ein `admin_event` ohne Secret |
| P2 | Zähler zurückgesetzt | nächste Anfrage von A | 200; der Fake Provider hat P_neu empfangen, kein Request trägt P_alt |
| P3 | Stand nach P2 | Header-Aufzeichnung des Fake Providers wird geprüft | der Gateway-Schlüssel des Clients wurde nicht weitergereicht |
| P4 | Stand nach P2 | Senken werden geprüft | weder P_alt noch P_neu in Datenbank (nur `secret_ref`), Logs, API-Antworten oder Backup |

### 8.3 Erwartetes Ergebnis

Der alte API-Key wird beim ersten Request nach dem Widerruf mit 401 abgelehnt, ohne Provideraufruf. Der neue Schlüssel funktioniert. Das neue Provider-Secret wirkt ab dem nächsten Request. Kein Schlüsselmaterial in Senken.

Annahme: Master v0.2 beschreibt keinen Rotationsablauf mit Überlappung (GAP-RA-29). Der Entwurf prüft die Reihenfolge «neu ausstellen, dann alt widerrufen». Die Rotation des Peppers und des Backup-Schlüssels ist nicht Teil dieses Entwurfs (Offene Punkte Nr. 4).

## 9. Negativvarianten

| ID | Variante | Erwartung | Fixture |
|---|---|---|---|
| N1 | Beschädigtes Backup (16 Bytes in der Mitte gekippt) | Restore bricht mit Fehler ab; Dienst wird nicht freigegeben; Data Plane liefert kein 200; kein Teilbestand wird bedient; kein Request am Fake Provider | T12-R-03 |
| N2 | Abgeschnittenes Backup (60 % der Länge) | wie N1 | T12-R-04 |
| N3 | Restore mit falschem Schlüssel | Backup nicht lesbar; Restore scheitert; keine Freigabe | T12-R-05 |
| N4 | Restore ohne Löschaufträge: Information über die Löschung von B ist nicht verfügbar oder der Schritt wird übersprungen | Freigabe wird verweigert; Dienst öffnet nicht; Alarm; B ist über keine Route erreichbar | T12-D-04 |
| N5 | Nebenwirkung der Löschung von B auf Nachbartenants; A enthält bewusst eine Zeile mit derselben `id` wie eine Zeile von B (Schlüssel `(tenant_id, id)`) | Fingerabdruck von A und C unverändert, die Zeile von A mit gleicher `id` besteht; A arbeitet weiter | T12-D-02 |
| N6 | RLS nach Restore | `ENABLE` und `FORCE` auf jeder Tabelle mit `tenant_id`; eine Tabelle ohne `FORCE` lässt die Übung scheitern. Gegenprobe: In einer Wegwerf-Kopie wird auf einer Tabelle `FORCE` entfernt; die Katalogprüfung meldet genau diesen einen Befund | T12-R-02 |
| N7 | Abgebrochener Löschauftrag (Abbruch nach drei Tabellen) | Wiederaufnahme endet abgeschlossen; kein zweiter Auftrag; B-Zeilen 0 | T12-D-05 |
| N8 | Löschauftrag für Mandant mit Legal Hold (Annahme) | Auftrag blockiert; keine Zeile gelöscht | T12-D-06 |
| N9 | Nie ausgestellter Schlüssel | 401; kein Request am Fake Provider | T12-K-03 |
| N10 | Neues Provider-Secret nicht lesbar (Annahme) | kein Rückgriff auf P_alt; kein Provideraufruf; Fehler ohne Rohtext des Secret Store | T12-K-05 |
| N11 | Restore eines Backups, das vor dem Widerruf von S_alt entstand | S_alt bleibt nach der Freigabe ungültig (401, kein Provideraufruf) | T12-K-06 |
| N12 | Backup enthält Kanarien | jeder Treffer blockiert; ohne gefundene Kontrollprobe ist der Lauf ungültig | T12-R-06 |

Zu N4: Master v0.2 §05 verlangt die erneute Anwendung, sagt aber nicht, was geschieht, wenn sie nicht möglich ist. Die Erwartung «keine Freigabe» folgt aus der Leitplanke fail closed und ist als Änderungsvorschlag Ä1 geführt.

Zu N11: Master v0.2 §05 nennt nur Löschaufträge. Ein Restore macht ohne Gegenmassnahme auch widerrufene Schlüssel wieder gültig, was §04 («sofortiger Widerruf») widerspricht. Änderungsvorschlag Ä2.

## 10. Vorlage Testprotokoll

Je Übung ein Protokoll. Ablage unter `docs/quality/evidence/t12/` (Annahme zum Pfad; Master v0.2 §10 verlangt «Evidence im Repo, keine Rohdaten»). Das Protokoll enthält keine Schlüssel, Secrets, Kanarien-Werte, Prompt- oder Antworttexte und keine Personendaten; als Freigebende stehen Rollen, keine Namen.

```markdown
# T12-Protokoll: <Übung 1 Restore | Übung 2 Löschung | Übung 3 Rotation>

| Feld | Wert |
|---|---|
| Protokoll-ID | T12-<Ü1|Ü2|Ü3>-<JJJJMMTT>-<laufende Nr.> |
| Datum, Beginn und Ende (UTC) | |
| Umgebung | <ephemer | Staging | Zielumgebung>, Variante <A SaaS | B On-Prem> |
| Software-Stand | Commit, Image-Digests, Migrationsstand |
| Runbook und Version | |
| Fixture-Stand | Dateiname, SHA-256 der Fixture-Datei |
| Ausführende Rolle | |

## Schritte
| Nr. | Schritt (Kennung aus Testentwurf) | Ergebnis (erfüllt / nicht erfüllt) | Zeitstempel (UTC) | Bemerkung |
|---|---|---|---|---|

## Messwerte
| Messwert | Grenzwert | Gemessen |
|---|---|---|
| RTO (t4 − t0) | ≤ 4 h | |
| RPO (t0 − t_m) | ≤ 24 h | |
| Konfiguriertes Backup-Intervall | | |
| Alter und Art des Backups (regulär / für den Test erzeugt) | | |
| Angewandte Löschaufträge nach Restore | | |
| Zeilen des gelöschten Mandanten nach Lauf / nach Restore | 0 / 0 | |
| Abweichende Tabellen bei Nachbartenants | 0 | |
| Tabellen mit tenant_id ohne ENABLE oder ohne FORCE | 0 | |
| Requests am Fake Provider mit altem Schlüssel | 0 | |
| Status erster Request mit altem Schlüssel | 401 | |
| Canary-Treffer (Klasse S, K, Hash) / Kontrollprobe gefunden | 0 / ja | |

## Negativvarianten
| ID | Ergebnis (erfüllt / nicht erfüllt) | Bemerkung |
|---|---|---|

## Ergebnis
<bestanden | nicht bestanden | ungültig> mit einem Satz Begründung.

## Abweichungen
| Nr. | Abweichung vom Entwurf oder vom Runbook | Bewertung | Folgeticket |
|---|---|---|---|

## Freigabe
| Rolle | Entscheid | Datum |
|---|---|---|
| Betrieb | | |
| Security Engineer | | |
| Privacy Owner (nur Übung 2) | | |
```

Nicht zutreffende Messwerte einer Übung werden mit «entfällt» gefüllt, nicht gelöscht.

## 11. Rückverfolgung

Nur IDs, die in den genannten Dokumenten vorhanden sind. Restore und Tenant-Löschung haben keine P-Anforderung; ihr Anker liegt in §05 und §08 (so auch im Anforderungskatalog Teil B).

| Schritt / Variante | Master v0.2 | Katalog-IDs (`docs/requirements`) | Invarianten | Tickets |
|---|---|---|---|---|
| R1 bis R4, R7 | §05 Retention; §08 Ziele, CI/CD, Release Gate | DAT-043, DAT-044, SEC-078, NFR-005, NFR-006, OPS-049, OPS-058, OPS-064 | INV-02 | OPS-01, QA-09 |
| R5, N6 | §05 Tenant Enforcement | DAT-025, DAT-032 | INV-22, INV-34 | DB-01, OPS-01 |
| R8, N12 | Leitplanken; §04 Audit und Fehler | SEC-007, DAT-005 | INV-13, INV-38 | AUD-01, OPS-01 |
| N1 bis N3 | §04 Auth und Schlüssel (verschlüsselte Backups); Leitplanke fail closed | SEC-078, DAT-043 | INV-02 | OPS-01 |
| D1, D7 | §05 Retention (Widerruf sofort) | DAT-046, SEC-073 | INV-27 | IAM-01 |
| D2, D9, N7 | §05 Datenmodell und Retention | DAT-021, DAT-045, DAT-047 | INV-35 | OPS-01, AUD-01 |
| D3 bis D5, N5 | §05 Tenant Enforcement; §06 Fehlervertrag | DAT-038 | INV-22, INV-24 | DB-01 |
| D6, D8, N4 | §05 Retention | DAT-044 | INV-02 | OPS-01, DB-18 |
| N8 | §05 Retention (Legal Holds) | DAT-047 | – | OPS-01 |
| K1 bis K6, N9 | §01 P01; §04 Auth und Schlüssel; §06 Control Plane | FR-009, FR-010, SEC-073, API-046, API-047, API-059 | INV-27, INV-29, INV-35 | IAM-01 |
| P1 bis P4, N10 | §04 Secret Exposure, Auth und Schlüssel; §08 Release Gate | SEC-041, OPS-067, API-049 | INV-28, INV-29, INV-08 | ROUTE-01, OPS-01 |
| N11 | §04 Auth und Schlüssel | SEC-073 | INV-27 | IAM-01, OPS-01, DB-18 |

Bezug zu bestehenden Befunden: GAP-DATA-08, RISK-DATA-03, Ticket DB-18 (Sperr- und Löschjournal) sowie Testfall T05-40 (`docs/architecture/datenmodell-und-mandantentrennung.md`), GAP-RA-12 und GAP-RA-29 (`docs/requirements/anforderungskatalog-teil-a.md`), GAP-QA-10 (`docs/quality/teststrategie.md`). SEC-049 (Audit-Export in getrennten Speicher) ist im Katalog T12 zugeordnet, wird hier aber nicht geprüft, weil der Mechanismus von ADR-006 abhängt (Offene Punkte Nr. 5).

## 12. Fixture und Gültigkeitsprüfung

Format: JSON Lines, UTF-8, ein Objekt pro Zeile. Pflichtfelder `id`, `tags`, `note`. Fallbezogen: `kind` (`seed` oder `case`), `scenario` (`restore`, `deletion`, `rotation`), `given`, `when`, `expect`. Synthetische Secrets stehen ausschliesslich in `text_parts` und werden erst zur Laufzeit verkettet. Die Felder `start`/`end` aus Charter §10.7 entfallen, weil T12 keine Erkennungs-Spans prüft.

Geprüft am 15.12.2026 mit der Python-Standardbibliothek, ausgeführt im Wurzelverzeichnis des Repositorys:

```bash
python3 -I -c '
import json,re,sys
ok=re.compile(r"(^|\.)(example\.(com|org|net)|example|test|invalid)$")
ids=set(); n=0; groups={}
for i,l in enumerate(open(sys.argv[1],encoding="utf-8"),1):
    o=json.loads(l); n+=1
    assert all(k in o for k in ("id","tags","note")) and isinstance(o["tags"],list), i
    assert o["id"] not in ids and "\u00df" not in l, i; ids.add(o["id"])
    assert all(ok.search(d) for d in re.findall(r"@([A-Za-z0-9.-]+)",l)), i
    assert "text_parts" in o or not {"secret","unknown-key"} & set(o["tags"]), i
    g=o.get("scenario",o["kind"]); groups[g]=groups.get(g,0)+1
print("OK", n, "Zeilen,", len(ids), "eindeutige IDs,", json.dumps(groups,sort_keys=True))
' docs/quality/testfaelle/fixtures/t12-restore-loeschung-rotation.jsonl
```

Ergebnis:

```text
OK 27 Zeilen, 27 eindeutige IDs, {"deletion": 6, "restore": 6, "rotation": 6, "seed": 9}
```

Geprüft wurden: gültiges JSON je Zeile, Pflichtfelder, eindeutige IDs, nur reservierte E-Mail-Domains, kein Eszett, `text_parts` bei jeder Zeile mit Tag `secret` oder `unknown-key`. Nicht geprüft wurde das Verhalten des Gateways; es existiert noch kein Produktcode.

## 13. Änderungsvorschläge

| Nr. | Vorschlag | Begründung |
|---|---|---|
| Ä1 | §05 Retention ergänzen: Nach einem Restore bleibt der Dienst gesperrt, bis die Löschaufträge angewandt sind; ist das nicht möglich, erfolgt keine Freigabe. | Ohne diese Regel kann ein gelöschter Mandant nach einem Restore wieder bedient werden (N4). Entspricht der Leitplanke fail closed. |
| Ä2 | §05 Retention ergänzen: Nach einem Restore werden neben Löschaufträgen auch Widerrufe (API-Keys, Mitgliedschaften) erneut angewandt. | §04 verlangt sofortigen Widerruf; ein Restore hebt ihn sonst auf (N11). Deckt sich mit GAP-DATA-08. |
| Ä3 | §10 T12 um ein Wiederholungsintervall ergänzen (Vorschlag: Restore-Übung nächtlich ephemer, vor jedem Release auf Staging). | Ein einmaliges Protokoll veraltet (GAP-QA-10). |

## Offene Punkte

1. **Quelle der Löschaufträge nach Restore.** Offen ist, wo die Information liegt, die einen Restore überlebt (externes Journal gemäss GAP-DATA-08 oder andere Lösung). Der Test ist davon unabhängig formuliert; die Testhilfe für N4 hängt davon ab.
2. **Was bleibt vom gelöschten Mandanten.** Der Katalog verlangt, dass der Deletion Job «alle Zeilen des Tenants» entfernt (DAT-045), der Datenmodell-Entwurf sieht einen Grabstein in `tenants` und den Verbleib von `deletion_jobs` vor. Bis zum Entscheid zählt D2 beide Tabellen getrennt aus und weist sie im Protokoll aus.
3. **Messpunkte RTO und RPO.** Start- und Endpunkt sind in der Spezifikation nicht festgelegt (Katalog NFR-006, M-04). Dieser Entwurf verwendet t0 (Störungserklärung) bis t4 (Smoke-Test bestanden). Ebenfalls offen: ob 24 h Verlust von Audit-Metadaten zulässig sind (NFR-005).
4. **Umfang der Secret-Rotation.** Das Release Gate nennt «Secret-Rotation» ohne Aufzählung (OPS-067). Dieser Entwurf deckt API-Key und Provider-Secret ab. Pepper (SEC-041), Backup- und KMS-Schlüssel brauchen ein eigenes Verfahren und eigene Testfälle nach ADR-007.
5. **Audit-Export.** SEC-049 ist T12 zugeordnet, aber erst nach ADR-006 prüfbar.
6. **Auslöser für Löschung und Rotation.** Endpunkte für Deletion Jobs und eine eigene Rotations-Operation fehlen im API-Vertrag (GAP-RA-12). K1 und K3 nutzen die vorhandenen Endpunkte «Schlüssel erstellen» und «Schlüssel widerrufen». Für das Provider-Secret kennt §06 nur `GET/POST /api/v1/provider-configs`; ob P1 eine neue Konfiguration anlegt oder eine neue Secret-Version unter derselben `secret_ref` schreibt, ist offen (Annahme in der Fixture: neue Version unter derselben `secret_ref`).
7. **Legal Hold.** In Master v0.2 §05 erwähnt, aber nicht modelliert. N8 gilt nur, wenn das Feld eingeführt wird.
8. **Statuscode bei nicht lesbarem Provider-Secret (N10).** 502 oder 503 ist nicht festgelegt.
9. **Karenzfrist und Backups.** Ein gelöschter Mandant bleibt bis zu 30 Tage in verschlüsselten Backups enthalten (§05). Ob und wie das vertraglich ausgewiesen wird, braucht rechtliche Prüfung; T12 prüft nur, dass er nach einem Restore nicht wieder bedient wird.
