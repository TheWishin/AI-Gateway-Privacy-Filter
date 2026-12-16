# CI/CD-Pipeline: Stufen, Pflichtprüfungen und Abbruchregeln

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §08 CI/CD, §08 Release Gate, §04 Supply Chain, §04 Audit und Fehler, §10 Testmatrix T01–T20 und Release Gates, §11 Ticket SEC-01, §12 Arbeitsweise 4 · Rolle: DevSecOps-Ingenieur

## 1. Zweck und Abgrenzung

Dieses Dokument legt je Pipeline-Stufe Auslöser, Eingaben, Nachweis, Pflichtstatus und Abbruchregel fest, trennt Pull-Request-, Hauptzweig- und Release-Lauf und definiert die Härtung der Pipeline selbst. Es konkretisiert «Pipeline blockiert Findings» (SEC-01).

Es baut auf vorhandenen Dokumenten auf und wiederholt sie nicht:

| Thema | Massgebliches Dokument |
|---|---|
| Stufenmodell S1–S12, Pull-Deploy, Umgebungen | `docs/infrastructure/infrastrukturplanung.md` Abschnitte 4, 8.1, 8.2, 14 |
| Werkzeuge, Versionen, Lizenzen, Pinning, SBOM, Signatur, CVE-Fristen | `docs/architecture/tech-stack-und-lizenzen.md` Abschnitte 4.7, 8.1–8.5 |
| CI als Merge-Gate, Lockerungen, Agentenrechte, Repository-Einstellungen | `docs/process/engineering-handbuch.md` Abschnitte 10, 12.4, 15, 16 |
| Canary-Konzept, Testebenen | `docs/quality/teststrategie.md` Abschnitt 7; `docs/quality/suiten/kanarien-lecktests.md` |

Die Stufennummern S1–S12 sind die der Infrastrukturplanung 8.1. Werkzeugnamen stehen hier nur als Verweis; die Auswahl liegt in den Paketen zu Geheimnis-Scan, statischer Analyse und Abhängigkeitsrichtlinie.

## 2. Laufarten

| Laufart | Auslöser | Stufen | Geheimnisse | Schreibrechte | Ergebnis |
|---|---|---|---|---|---|
| PR-Lauf | `pull_request` gegen `main` (auch aus Forks) | S1–S5 | keine | keine (Token nur lesend) | Pflicht-Checks für das Merge-Gate G0 |
| Hauptzweig-Lauf | `push` auf `main` (nur über Squash-Merge) | S1–S5 erneut, dann S6–S8 | nur Environment `staging`-Kontext in S7; OIDC-Identität nur in S6 | S6: Image-Push, Attestierung | signierter Digest-Satz, Staging-Stand, E2E-/DAST-Bericht |
| Release-Lauf | annotierter Tag `v*` (gesetzt durch Release-Rolle, Handbuch 12.3) | Verifikation, S9–S12 | nur Environment `production` | keine Repository-Schreibrechte | Freigabeprotokoll, Deploy-, Smoke- oder Rollback-Protokoll |
| Nachtlauf | Zeitplan auf `main` | S4 erneut, Restore-Test (T12), kurzer Lastlauf (T11), SBOM-Neuprüfung | keine | keine | Scan-, Last- und Restore-Bericht |
| On-Prem-Lauf | `onprem-bundle.yml` (Infrastrukturplanung 8.1, 15) für G2/G3 mit On-Prem-Variante | Bundle aus befördertem Digest-Satz, T15 in netzisoliertem Job | keine | keine | Offline-Install-/Upgrade-Protokoll (RG-11), Kunden-SBOM (RG-12) |
| GPU-Lauf | manuell, ausserhalb der PR-Pipeline (Infrastrukturplanung 8.2) | T16–T20 | keine | keine | Benchmark-Evidenz gegen festen Commit von `main` |

**Regel R-01 (build once):** Der Release-Lauf baut nicht neu. Er befördert genau den Digest-Satz, den der Hauptzweig-Lauf für den getaggten Commit gebaut, signiert und in Staging geprüft hat. Fehlt für den Commit ein grüner S8-Nachweis, bricht der Release-Lauf ab. Das Ablaufbild im Handbuch 12.5 zeigt «Build und Staging» nach dem Tag; R-01 verlegt den Build vor den Tag (Abgleich: Abschnitt 10).

## 3. Stufentabelle

Legende Status: **P** = Pflicht (blockiert), **H** = Hinweis (blockiert nicht, erzeugt Ticket). Zeitlimit = `timeout-minutes` des Jobs (Annahme, nach zwei Sprints anhand gemessener Laufzeiten nachschärfen).

| Stufe | Auslöser | Eingaben | Status | Abbruchbedingung | Nachweis (Artefakt) | Bezug Tests / Gate | Zeitlimit |
|---|---|---|---|---|---|---|---|
| S1 Lint und Typecheck | PR, main | Quellcode, Lockfiles, Workflows, Dockerfiles, Compose | P | ein Lint- oder Typfehler; Lockfile nicht aktuell; Workflow-Lint meldet Befund; Repo-Hygiene (synthetische Daten, Schreibweise) meldet Befund | Lint- und Typbericht (Job-Zusammenfassung) | Handbuch 10.1; Charter §11; §10 Testdaten; INV-38; Voraussetzung für RG-10 | 10 |
| S2 Unit | PR, main | Quellcode, synthetische Fixtures (`tests/fixtures`) | P | ein Test rot; Testanzahl einer Sicherheitssuite sinkt gegenüber `main` ohne Lockerungs-PR; Coverage der Privacy-Engine unter Schwelle (Schwelle: offener Punkt) | JUnit-XML ohne Testausgaben, Coverage-Zahl | T01, T02, T04, T09, T13 (deterministische Teile); INV-03, INV-05 | 15 |
| S3 Integration | PR, main | Service-Container PostgreSQL mit RLS und getrennten Rollen, Fake Provider, Test-OIDC | P | ein Test rot; RLS-Selbsttest (App-Rolle ohne BYPASSRLS, `FORCE` aktiv) schlägt fehl; Fake Provider meldet unzulässigen Canary | JUnit-XML, Fake-Provider-Protokoll (nur IDs) | T03, T05, T06, T09, T10, T11 (Atomarität der Limits, 64-KiB-Grenze), T14; INV-21–INV-24 | 20 |
| S4a Abhängigkeitsprüfung (SCA) | PR, main, Nachtlauf | Lockfiles, Schwachstellendatenbank | P / H | kritisch oder hoch in Laufzeitabhängigkeit ohne gültige, befristete Ausnahme (VEX); jeder Eintrag mit OSV-Präfix `MAL-` (zusätzlich Sicherheitsvorfall). Mittel und niedrig: H | SCA-Bericht (SARIF oder JSON) | §04 Supply Chain; Tech-Stack 8.5; RG-05 | 10 |
| S4b Geheimnis-Scan | PR (Diff und PR-Commits), main (volle Historie im Nachtlauf) | Git-Historie, Arbeitsbaum | P | jeder Fund, auch in Testdateien, ausser dokumentiertem Fehlalarm mit Freigabe Security Engineer | redigierter Scan-Bericht | §04 Secret Exposure; INV-28, INV-38; RG-05 | 10 |
| S4c SAST | PR, main | Quellcode, eigene Regeln im Repo | P / H | Befund aus eigener Projektregel (z. B. Logging von Request-Body, `pull_request_target`, Rohtext in Ausnahme) oder Schweregrad hoch: P; übrige Befunde: H | SARIF-Bericht | §04; Invarianten INV-14, INV-17; RG-05 | 15 |
| S4d SBOM | PR (Erzeugung), main (Archiv) | Lockfiles | P | SBOM-Erzeugung schlägt fehl oder ist leer; Komponente ohne Lizenzangabe | CycloneDX-JSON | §04 Supply Chain; §08 Release Gate «SBOM für Kunden»; RG-12 | 10 |
| S4e Lizenzprüfung | PR, main | SBOM aus S4d, Lizenz-Erlaubnisliste | P | Lizenz nicht auf Erlaubnisliste oder unbekannt; Modell ohne Lizenzeintrag in `models.lock` | Lizenzbericht | §04 Lizenzreview; T20 (Lizenzanteil) | 5 |
| S4f IaC-/Compose-Policy | PR, main | `infra/`, Compose, Dockerfiles | P | Image ohne Digest; Container als root; Docker-Socket-Mount; fehlende Limits (Infrastrukturplanung 5.4) | Policy-Bericht | §08 Baseline; INV-39, INV-40; RG-02 (Teil) | 5 |
| S5 Image-Bau und Stack-Test | PR (ohne Push), main | Dockerfiles mit Basis-Digests, Ergebnis S1–S4 | P | Bau schlägt fehl; Canary-Fund in einer Senke (Nulltoleranz, kein Wiederholungslauf, QA-165); Kontroll-Canary nicht gefunden (Lauf ungültig = rot); unerlaubter Egress; Image-Scan kritisch oder hoch | Canary-Bericht (Senke × Pfad × Canary-ID, ohne Werte), Egress-Bericht, Image-Scan | T07, T08, T13, T19 (ohne GPU); INV-13, INV-14; RG-13 | 30 |
| S6 Build, SBOM, Signatur, Provenance | main | Commit von `main` nach grünem S1–S5 | P | Build nicht reproduzierbar gegenüber S5-Digest (Annahme: Vergleich der Layer-Digests); Signatur oder Attestierung schlägt fehl | Digest-Liste, Image-SBOM, Signaturen, Provenance-Attestierung | §04 Supply Chain; Tech-Stack 8.2, 8.3; INV-39; RG-12 (Image-SBOM) | 30 |
| S7 Deploy Staging | main nach S6 | signiertes Release-Manifest | P | Signatur- oder Identitätsprüfung auf dem Staging-Host schlägt fehl; Expand-Migration schlägt fehl; Health nicht bereit innerhalb Frist | Deploy-Protokoll mit Digest und Migrationsstand | §08 Environments; Migrationen expand/contract; INV-39; Voraussetzung für RG-07, RG-09 (Übungen in Staging) | 20 |
| S8 E2E und DAST | main nach S7 | Staging-Stand, synthetische Testkonten | P für Release | E2E rot; DAST-Befund hoch oder kritisch; Browser-Canary in Speicher oder Cache; Egress- oder Canary-Alarm löst nicht aus | E2E-Bericht, DAST-Bericht, Alarm-Selbsttest, Lastbericht (RC) | T01, T04, T08 (Browser), T11 (Lastprofil, für RC), T13, UX-E2E; RG-05, RG-10 | 45 |
| S9 Manuelle Freigabe | Release | Release-Ticket, Nachweise RG-01–RG-13 | P | Freigabe fehlt, abgelehnt oder vom Auslöser selbst erteilt; Gate-Stufe G1–G3 nicht erfüllt | Freigabeprotokoll (Rolle, Datum, Digest) | §08 Release Gate; §10 Release Gates; Handbuch 12.4 | Wartezeit max. 30 Tage auf Environment-Freigabe (Plattformgrenze, Q-04); danach neuer Release-Lauf |
| S10 Deploy Production | Release nach S9 | Manifest mit befördertem Digest-Satz | P | Signaturprüfung auf dem Host schlägt fehl; Operatorbestätigung auf dem Host fehlt | Deploy-Protokoll | §08; Handbuch 15.1 Nr. 4–5; INV-39; produktive Kundendaten erst nach G3 (§10 Release Gates) | 20 |
| S11 Smoke-Test | Release nach S10 | synthetische Transaktion über Monitoring-Servicekonto | P | Smoke-Test rot oder nicht innerhalb Frist | Smoke-Bericht | §08 CI/CD; löst bei Rot S12 aus (RG-09) | 10 |
| S12 Rollback | automatisch bei S11 rot; sonst Runbook | vorheriges Manifest | P (bei Auslösung) | Rollback schlägt fehl → Incident gemäss §04 Incident Response | Rollback-Protokoll | RG-09; T12 (Teil) | 20 |

**Abdeckung §08 CI/CD:** Lint/Typecheck → S1; Unit → S2; Integration (echte PostgreSQL-RLS, Fake Provider) → S3; dependency/secret/SAST/SBOM/license → S4a–S4e; image build/sign → S5 und S6; staging → S7; E2E/DAST → S8; manuelle Freigabe → S9; deploy → S10; smoke test → S11; rollback → S12.

**Änderungsvorschlag ÄV-01:** §08 nennt «image build/sign» als eine Stufe nach den Scans. Vorschlag: Image-Bau (ohne Push, ohne Signatur) bereits im PR-Lauf (S5), Signatur nur im Hauptzweig (S6). Begründung: Canary- und Egress-Tests (T07, T08) brauchen das gebaute Image vor dem Merge; Signaturrechte im PR-Lauf würden Fork-Code Zugang zur Signatur-Identität geben.

**Annahme A-01 (Demo-Schnitt D1, Charter §13):** D1 nutzt SQLite statt PostgreSQL und wird nicht deployt. Für D1 gelten S1, S2, S4a, S4b, S4d, S4e und S5 als Pflicht; S3 läuft als API-Integrationstest gegen SQLite mit Fake Provider, der RLS-Anteil ist bis Ticket DB-01 nicht anwendbar und im Bericht als «nicht anwendbar (D1)» ausgewiesen, nicht als bestanden. S4c ist in D1 Hinweis. S6–S12 entfallen für D1.

## 4. Ablauf der drei Laufarten

```mermaid
flowchart TB
  subgraph PRL["Pull-Request-Lauf (Token lesend, keine Secrets)"]
    P0["PR gegen main"] --> PA{{"Fork? Freigabe des<br/>Laufs durch Maintainer"}}
    PA --> P1["S1 Lint/Typecheck"] --> P2["S2 Unit"] --> P3["S3 Integration<br/>Postgres RLS, Fake Provider"]
    P3 --> P4["S4 SCA, Secrets, SAST,<br/>SBOM, Lizenz, IaC"] --> P5["S5 Image-Bau ohne Push<br/>Canary, Egress, Image-Scan"]
    P5 --> PR1{{"FREIGABE G0:<br/>Review + Security-Review<br/>bei sensitiven Pfaden"}}
  end
  subgraph MAIN["Hauptzweig-Lauf"]
    M0["Squash-Merge auf main"] --> M1["S1-S5 erneut<br/>auf Merge-Stand"] --> M6["S6 Build, SBOM,<br/>Signatur, Provenance<br/>(id-token nur hier)"]
    M6 --> M7["S7 Staging<br/>Host zieht signiertes Manifest"] --> M8["S8 E2E und DAST"]
  end
  subgraph REL["Release-Lauf (Tag v*)"]
    R0["Tag durch Release-Rolle"] --> RV["Verifikation: Digest des<br/>Commits signiert, S8 grün"]
    RV --> R9{{"FREIGABE S9:<br/>Environment production,<br/>Vier-Augen, kein Self-Review"}}
    R9 --> R10{{"FREIGABE S10:<br/>Operator bestätigt auf Host"}}
    R10 --> R11["S11 Smoke-Test"]
    R11 -->|rot| R12["S12 Rollback auf<br/>vorheriges Manifest"]
    R11 -->|grün| RD["Release abgeschlossen"]
  end
  PR1 --> M0
  M8 -.->|"Nachweis je Commit"| RV
```

## 5. Abbruch- und Statusregeln (SEC-01)

1. **Fail fast:** Eine rote Pflichtstufe bricht alle nachfolgenden Stufen desselben Laufs ab. Parallele Teilstufen von S4 laufen zu Ende, damit der Bericht vollständig ist, das Ergebnis bleibt rot.
2. **Fehlend = rot:** Übersprungene, abgebrochene oder durch Zeitlimit beendete Pflichtstufen zählen als rot (Handbuch 10.1 Nr. 1). Ein Pfadfilter darf Pflicht-Checks nicht überspringen; Jobs ohne relevante Änderung melden explizit «grün, nicht betroffen».
3. **Kein `continue-on-error`** in Pflichtjobs. Hinweisjobs dürfen es verwenden und schreiben ihren Befund in die Job-Zusammenfassung und als Ticket.
4. **Wiederholung:** Ein Infrastrukturfehler (Runner, Registry nicht erreichbar) darf einmal neu gestartet werden. Sicherheitsfunde (S4b, Canary in S5/S8, Egress) werden nie durch Wiederholung «grün» (QA-165).
5. **Ausnahmen** für Scan-Befunde sind befristet (höchstens 30 Tage, Annahme), begründet, mit Ticket und als VEX-Aussage im Repo abgelegt (Tech-Stack 8.5). Eine abgelaufene Ausnahme macht den Befund wieder blockierend. Jede neue Ausnahme ist eine Lockerung (Handbuch 15.4).
6. **Hinweis → Pflicht:** Jeder Hinweisstatus trägt ein Zieldatum, ab dem er Pflicht wird; die Liste steht in der Workflow-Datei als Kommentar und im Changelog.
7. **Roter `main`** stoppt die Linie (Handbuch 10.1 Nr. 6); S6–S8 laufen nur für Commits mit grünem S1–S5.
8. **Schwellenänderungen** (Schweregrad, Coverage, Zeitlimits nach oben) sind Änderungen an sensitiven Pfaden (`.github/`) mit Security-Review.

## 6. Härtungsregeln der Pipeline

Quellen: Q-01 bis Q-12 in Abschnitt 9. Regeln mit [V] sind Vorschläge dieses Pakets.

1. **H-01 Pinning:** Jede fremde Action wird auf die vollständige Commit-SHA gepinnt, mit Versionskommentar; die SHA wird gegen das Upstream-Repository geprüft, nicht gegen einen Fork (Q-01). Das bestehende `ci.yml` erfüllt das bereits.
2. **H-02 Lockfile für Actions [V]:** GitHub beschreibt Lockfiles für Workflow-Abhängigkeiten (`.github/workflows/actions.lock`, erzeugt mit der CLI-Erweiterung `gh actions-lock`), die auch transitive Actions auf Commits pinnen und die Identität des Quell-Repositorys prüfen; sie gelten als stärkster Schutz und ersetzen SHA-Pinning für teilnehmende Repositorys (Q-01, Q-02). Wiederverwendbare Workflows (`jobs.<id>.uses`) deckt das Lockfile nicht ab (Q-02). Verfügbarkeit für persönliche Konten und Status (Vorschau oder allgemein): nicht belegt, offener Punkt. Bis zur Klärung gilt H-01.
3. **H-03 Token-Rechte:** Workflow-Ebene `permissions: contents: read` (bzw. `{}`), Erhöhung nur je Job. Wird eine Berechtigung angegeben, stehen alle nicht genannten auf `none` (Q-03). `id-token: write`, `attestations: write` und `packages: write` nur im Job S6. Kein Job erhält `contents: write`; Tags und Release-Notizen setzt ein Mensch. **Annahme:** S6 erzeugt und signiert auch das Release-Manifest (Digest-Satz plus Migrationsstand); S7 und S10 stellen dieses unveränderte Manifest nur bereit und signieren nichts. Bereitstellungsweg und die dafür nötigen Rechte sind offen (Abschnitt 10).
4. **H-04 Repository-Standard:** Standardrechte des Tokens nur lesend und «Allow GitHub Actions to create and approve pull requests» aus (Handbuch 16, dort Quelle Q22).
5. **H-05 Trigger:** PR-Läufe nur über `pull_request`. `pull_request_target` wird nicht verwendet; GitHub warnt, dass solche Workflows Schreibrechte und Zugriff auf Secrets haben können und nicht vertrauenswürdigen Code nicht auschecken dürfen (Q-01, Q-05). Kein Build über `issue_comment`. GitHub rät, auch `workflow_run` nicht mit nicht vertrauenswürdigen Pull Requests zu kombinieren (Q-01); `workflow_run` wird deshalb nicht für Folgeläufe von PR-Läufen verwendet.
6. **H-06 Forks:** Bei `pull_request` aus Forks werden keine Secrets übergeben und der Token ist nur lesend (Q-05). Fork-Läufe können die Freigabe eines Maintainers mit Schreibrecht verlangen (Q-06). Für öffentliche Repositorys bietet GitHub die Stufen «Require approval for first-time contributors who are new to GitHub», «Require approval for first-time contributors» und «Require approval for all external contributors» (Q-11); gesetzt wird die strengste, «Require approval for all external contributors».
7. **H-07 Secrets nur in Environments:** Staging- und Production-Secrets liegen ausschliesslich in den Environments `staging` und `production`, deren Secrets über Required Reviewers geschützt sind (Q-01; Infrastrukturplanung 8.2). Durch das Pull-Deploy hält GitHub keine Zugangsdaten zu Hosts. Secrets nie als JSON-, YAML- oder XML-Blob ablegen, weil die Maskierung strukturierte Daten nicht zuverlässig erkennt; je Wert ein eigenes Secret, abgeleitete Werte mit `::add-mask::` maskieren (Q-01).
8. **H-08 Skript-Injektion:** Keine Ausdrücke `${{ github.event.* }}` oder andere vom Nutzer beeinflussbare Kontextwerte direkt in `run:`; Übergabe über Umgebungsvariablen (Q-01). Statische Workflow-Prüfung in S1 (Werkzeug: Tech-Stack 4.7).
9. **H-09 Checkout:** `persist-credentials: false` in jedem Checkout (bereits in `ci.yml`). Standardmässig speichert die Checkout-Action den Token für spätere Git-Befehle (seit Version 6 in einer eigenen Datei unter `$RUNNER_TEMP` statt direkt in `.git/config`); `false` schaltet das ab (Q-12).
10. **H-10 Zeitlimits:** Jeder Job hat ein explizites `timeout-minutes` gemäss Stufentabelle. Ohne Angabe gilt der Vorgabewert von 360 Minuten (Q-03), auf GitHub-gehosteten Runnern zugleich die Plattformgrenze von 6 Stunden je Job (Q-04). Schritt-Zeitlimits sind ganze positive Zahlen, maximal 360 (Q-07). Auf eine Environment-Freigabe wartet ein Workflow höchstens 30 Tage; ein Workflow-Lauf inklusive Wartezeit und Freigaben endet nach spätestens 35 Tagen (Q-04).
11. **H-11 Cache-Vertrauen:** Cache-Schlüssel nur aus Lockfile-Hashes; nie Testausgaben, Datenbank-Volumes, Modellgewichte oder Secrets cachen (Q-09: Cache-Inhalte sind für jede Person mit Lesezugriff über einen PR erreichbar). PR-Caches sind auf den Merge-Ref beschränkt, Läufe mit Low-Trust-Triggern haben auf Default-Branch-Caches nur Lesezugriff (Q-09). [V] S6 stellt keinen Cache wieder her (sauberer Build), damit ein vergifteter Cache nicht in ein signiertes Image gelangt.
12. **H-12 Runner:** Nur GitHub-gehostete Runner mit fester Image-Bezeichnung (`ubuntu-24.04`, nicht `ubuntu-latest`); selbst gehostete Runner sollen für öffentliche Repositorys fast nie verwendet werden (Q-01). Der GPU-Lauf wird nicht als Runner registriert (Infrastrukturplanung 8.2).
13. **H-13 Werkzeugbezug:** CI-Werkzeuge per Image-Digest oder Prüfsumme, keine `curl … | sh`-Installation (Tech-Stack 8.1).
14. **H-14 Nebenläufigkeit:** `cancel-in-progress` nur für PR-Läufe; Hauptzweig- und Release-Läufe werden nicht abgebrochen, sondern in Reihe gestellt, damit kein Deploy halb abläuft. Das bestehende `ci.yml` setzt `cancel-in-progress: true` derzeit auch für `push` auf `main`; das wird mit SEC-01a auf PR-Läufe beschränkt.
15. **H-15 Agenten:** Kein Agentenkonto ist Required Reviewer eines Environments, Code Owner von `.github/` oder Inhaber von Signatur- oder Deploy-Rechten (§08 «keine KI-Agenten mit unbeschränkten Produktionsrechten»; Handbuch 15.2). Agenten lösen Läufe aus und lesen Ergebnisse, mehr nicht.
16. **H-16 Pipeline-Änderungen:** Änderungen unter `.github/` sind sensitive Pfade mit Security-Review über CODEOWNERS; jede Abschwächung ist eine Lockerung (Handbuch 10.1 Nr. 5, 15.4).

## 7. Keine Rohtexte, Canary-Werte oder Secrets in Logs und Artefakten

CI-Ausgaben des öffentlichen Repositorys sind öffentlich (Handbuch 10.1 Nr. 8). Bezug: §04 Audit und Fehler, §12 Arbeitsweise 4, T08, INV-13, INV-14, INV-28, INV-38.

1. **L-01 Nur IDs:** Tests, Fake Provider und Scanner geben Fall-ID, Canary-ID, Senke und Kategorie aus, nie Fixture-Text, Canary-Wert, Platzhalter-Zuordnung oder transformierten Text.
2. **L-02 Assertion-Ausgaben:** Die automatische Wertdarstellung des Testframeworks bei fehlgeschlagenen Vergleichen würde Fixture-Texte drucken. Sicherheits- und Fixture-Suiten verwenden Prüfhelfer, die nur IDs melden; zusätzlich ersetzt ein Hook die Vergleichsdarstellung durch einen redigierten Text (pytest-Hook `pytest_assertrepr_compare`: UNVERIFIZIERT (Modellwissen)). Captured Output wird nicht in JUnit-XML übernommen.
3. **L-03 CI-Log als Senke:** Die Ausgaben der Testschritte werden zusätzlich in eine Datei geschrieben und vom Canary-Scanner wie jede andere Senke durchsucht (Teststrategie 7). Ein Fund macht S5 bzw. S8 rot. Der Rohmitschnitt wird danach im Job gelöscht und nicht hochgeladen.
4. **L-04 Keine Diagnose-Dumps:** Kein `set -x`, kein Ausgeben von Umgebungsvariablen, kein `docker inspect` mit Umgebung, keine Container-Logs im Job-Log. Container-Logs des Stack-Tests werden nur gescannt, nicht ausgegeben oder hochgeladen. Debug-Logging der Plattform nur für Jobs ohne Secrets.
5. **L-05 Artefakt-Erlaubnisliste:** Hochgeladen werden nur JUnit-XML ohne Ausgaben, SARIF, SBOM, Signaturen, Attestierungen, Canary- und Egress-Berichte (ohne Werte), Freigabe- und Deploy-Protokolle. Verboten: Datenbank-Dumps, Container- und Browser-Logs, Netzwerkmitschnitte (HAR), Traces, Videos und Screenshots aus E2E, Core-Dumps. Ein Prüfschritt vergleicht die Artefaktliste mit der Erlaubnisliste und scannt jedes Artefakt vor dem Upload mit dem Canary- und Geheimnis-Scanner.
6. **L-06 Aufbewahrung:** Logs und Artefakte bleiben standardmässig 90 Tage gespeichert (Q-10). [V] Artefakte von PR-Läufen 14 Tage, Release-Nachweise gemäss Ablage des Tracks QA ausserhalb der Actions-Artefakte.
7. **L-07 Redigierte Scanner-Berichte:** Der Geheimnis-Scan gibt Funde nur redigiert aus (Option des gewählten Werkzeugs, siehe Paket Geheimnis-Scan; konkrete Option UNVERIFIZIERT (Modellwissen)). Ein Fund in einem Commit wird gemäss Handbuch 14.4 behandelt, nicht im Log diskutiert.
8. **L-08 Synthetische Fixtures:** Nur Fixtures aus `tests/fixtures` und den Testvektoren; Schlüsselformate nur als `text_parts` (Charter §11). Die Repo-Hygiene in S1 lässt nicht reservierte E-Mail-Domains und zusammenhängende Schlüsselformate scheitern.
9. **L-09 Fehlermeldungen der Pipeline-Skripte** enthalten weder Request-Bodies noch Provider-Fehlertexte des Fake Providers (QA-124 bettet dort absichtlich Canaries ein).
10. **L-10 Kein Prompt- oder Text-Hash** in Berichten, auch nicht zur Deduplizierung (§04 Audit und Fehler).

## 8. Auswirkungen auf das Backlog

| Ticket (Vorschlag) | Inhalt | Abhängigkeit |
|---|---|---|
| SEC-01a | Workflows `ci.yml` (S1–S5), `release-candidate.yml` (S6–S8), `release.yml` (S9–S12), `nightly.yml` gemäss Abschnitt 3 und 6; Dateinamen wie Infrastrukturplanung 8.1 | SEC-01 |
| SEC-01b | Artefakt-Erlaubnisliste und Upload-Prüfschritt (L-05), Log-Senke für Canary-Scanner (L-03) | QA-162 |
| SEC-01c | Redigierende Prüfhelfer und Assertion-Hook für Sicherheitssuiten (L-02) | – |
| SEC-01d | Repository-Einstellungen H-04, H-06 setzen und per lesender Abfrage belegen | PROC-02 |
| SEC-01e | Prüfung Actions-Lockfile (H-02) als Spike | – |

## 9. Quellen (Abruf jeweils 14.12.2026)

| ID | Quelle | Belegte Aussage |
|---|---|---|
| Q-01 | https://docs.github.com/en/actions/reference/security/secure-use | SHA-Pinning und Prüfung gegen Upstream; Lockfile als stärkster Schutz; Token-Standard nur lesend; Warnung zu `pull_request_target`; selbst gehostete Runner; Skript-Injektion über Umgebungsvariablen; keine strukturierten Secrets; `::add-mask::` |
| Q-02 | https://docs.github.com/en/actions/concepts/security/workflow-dependency-lockfiles | Datei `.github/workflows/actions.lock`, Erzeugung mit `gh actions-lock`, transitive Abhängigkeiten, wiederverwendbare Workflows nicht abgedeckt, erfüllt die Richtlinie «full-length commit SHA» |
| Q-03 | https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | nicht angegebene Berechtigungen werden `none`; Job-`timeout-minutes` Vorgabewert 360 |
| Q-04 | https://docs.github.com/en/actions/reference/limits | 6 Stunden je Job (GitHub-gehostet), 5 Tage (selbst gehostet), höchstens 30 Tage Wartezeit auf Environment-Freigaben, 35 Tage je Workflow-Lauf inklusive Warte- und Freigabezeit |
| Q-05 | https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows | keine Secrets und nur lesender Token bei Fork-PRs; Warnung zu `pull_request_target` inkl. Cache-Vergiftung |
| Q-06 | https://docs.github.com/en/actions/how-tos/manage-workflow-runs/approve-runs-from-forks | Freigabe von Fork-Läufen durch Maintainer mit Schreibrecht |
| Q-07 | https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | Schritt-`timeout-minutes` ganzzahlig, maximal 360 |
| Q-08 | entfällt (Vorgabewert Job-Zeitlimit jetzt über die offizielle Doku Q-03 belegt) | – |
| Q-09 | https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching | Cache-Bereiche je Ref, PR-Caches auf Merge-Ref, Low-Trust-Trigger nur lesend, keine sensiblen Daten im Cache |
| Q-10 | https://docs.github.com/en/actions/how-tos/manage-workflow-runs/remove-workflow-artifacts | Standardaufbewahrung 90 Tage für Logs und Artefakte |
| Q-11 | https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository | Stufen der Freigabe von Fork-PR-Läufen in öffentlichen Repositorys; Token-Standard bei neuen Repositorys persönlicher Konten |
| Q-12 | https://github.com/actions/checkout (README) | `persist-credentials` speichert den Token standardmässig, seit Version 6 in einer Datei unter `$RUNNER_TEMP`; `false` als Opt-out |

Werkzeugversionen und -lizenzen: siehe `docs/architecture/tech-stack-und-lizenzen.md` Abschnitt 4.7 und 12; Environments, Attestierungen und Signatur: Infrastrukturplanung 8.2 (Quellen Q33–Q36 dort).

## 10. Offene Punkte

1. **Actions-Lockfile (H-02):** Verfügbarkeit für Repositorys persönlicher Konten und Status (Vorschau oder allgemein) prüfen; bei Verfügbarkeit Empfehlung: einführen und H-01 als Rückfall behalten.
2. **Schwellen:** Coverage-Schwelle der Privacy-Engine (S2) und SAST-Schweregrad für Pflichtstatus (S4c) festlegen; Empfehlung: nach erstem Sprint aus gemessenem Stand, nur nach oben anpassbar.
3. **Reproduzierbarkeitsvergleich S5/S6:** ob Layer-Digests in der Praxis stabil sind, ist im Repo-Spike zu messen; sonst Vergleich auf SBOM-Ebene.
4. **D1-Profil (A-01):** Bestätigung durch Chefarchitekt/PO, dass S3 für D1 ohne RLS-Anteil als Pflicht gilt und der RLS-Anteil ab DB-01 nachgezogen wird.
5. **Fork-Freigabeoption (H-06):** «Require approval for all external contributors» bei Umsetzung von PROC-02 setzen und per lesender Abfrage belegen.
6. **Bereitstellung des Release-Manifests (H-03, Annahme):** Weg (Registry, Release-Anhang oder eigener Speicher) und die dafür nötigen Job-Rechte in S7/S10 festlegen, ohne `contents: write` und ohne Signaturrechte ausserhalb von S6. Empfehlung: Manifest als signiertes OCI-Artefakt neben den Images, Freigabe für Production allein über S9 und die Operatorbestätigung auf dem Host.
7. **Abgleich mit Handbuch 12.5 (R-01):** Das Handbuch zeigt den Build nach dem Tag, dieses Paket davor (build once). Empfehlung: Handbuch an R-01 angleichen, damit genau der in Staging geprüfte Digest-Satz ausgeliefert wird.
8. **Playwright-Traces (L-05):** Die Teststrategie (Abschnitt 4, Regeln für E2E UI) sieht Traces beim ersten Wiederholungslauf vor; L-05 verbietet den Upload von Traces. Empfehlung: Traces nur im Job erzeugen, mit dem Canary-Scanner prüfen und nicht hochladen; Teststrategie entsprechend präzisieren.
