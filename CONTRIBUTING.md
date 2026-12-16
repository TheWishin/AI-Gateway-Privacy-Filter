# Mitarbeit an Gateway AI

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Engineering Manager · Bezug: Master-Spezifikation v0.2

Dieses Dokument ist die Kurzfassung. Verbindlich und vollständig ist das [Engineering-Handbuch](docs/process/engineering-handbuch.md); bei Abweichungen gilt das Handbuch.

## Stand

Das Projekt befindet sich in der **Konzeptionsphase**. Das Repository enthält Konzeptdokumente und Validierungscode unter `spikes/`, keine implementierte oder geprüfte Lösung. Produktivcode entsteht erst nach dem Phase-Gate (Handbuch, Abschnitt 2). Als Erstes folgt danach der Demo-Schnitt D1: ein lauffähiges Demo mit ausschliesslich synthetischen Daten, kein Produktivsystem, entwickelt nach denselben Regeln wie alles andere.

## Wer beitragen kann

- **Team Gateway AI** (Menschen und KI-Agenten in den Rollen gemäss Handbuch, Abschnitt 4): Beiträge ausschliesslich über Pull Requests.
- **Externe:** Der Lizenzentscheid ist ausstehend (siehe `README.md`). Bis dahin werden **keine externen Code-Beiträge** angenommen (Vorschlag, Entscheid des Auftraggebers offen; Handbuch Abschnitt 19, Nr. 6). Hinweise auf Fehler in der Dokumentation sind als Issue willkommen.
- **Schwachstellen** werden nie als öffentliches Issue mit Details gemeldet, sondern gemäss [SECURITY.md](SECURITY.md).

## Das Repository ist öffentlich

Alles hier ist öffentlich einsehbar: Dateien, Historie, Issues, PR-Texte, Kommentare und CI-Protokolle. Nicht ins Repository gehören (Handbuch, Abschnitt 3):

- echte Daten jeder Art: Kundendaten, Produktionslogs, echte Prompts oder Antworten, Arbeitgeber-Code, interne Dokumente;
- personenbezogene Daten realer Personen (nur Rollen nennen);
- Secrets, auch nicht als Beispiel; Platzhalter müssen offensichtlich unecht sein;
- kommerziell Vertrauliches (Preise, Kosten, Pilotkunden, Wettbewerbsbewertung);
- Betriebsdetails produktiver Umgebungen und Details unbehobener Schwachstellen.

Erlaubt sind ausschliesslich **synthetische Daten**; E-Mail-Adressen nur mit reservierten Testdomains wie `example.test`.

## Die Regeln in Kürze

1. **Ticket zuerst.** Jede Änderung gehört zu genau einem Ticket `<EPIC>-nn`, das die Definition of Ready erfüllt (Handbuch 5.3).
2. **Branch von `main`:** `feat/<TICKET>-slug`, `fix/<TICKET>-slug`, `docs/<TICKET>-slug`, `spike/<TICKET>-slug` (Handbuch 6). Kein direkter Push auf `main`.
3. **Commits** nach Conventional Commits, englisch, mit Footer `Refs: <TICKET>` (Handbuch 7).
4. **Kleine Pull Requests:** ein Ticket, ein Zweck; PR-Titel englisch im Commit-Format; Beschreibung deutsch nach der [PR-Vorlage](.github/pull_request_template.md) mit allen Pflichtfeldern (Handbuch 8).
5. **Tests im selben PR,** negative Tests für Mandantengrenzen und Fail-closed zuerst.
6. **Unabhängiger Code-Review für jeden PR;** zusätzlicher Security-Review bei Änderungen an Privacy-Kern, Auth, Audit, Provider-Adaptern, Logging, Migrationen/RLS sowie CI/Infra (Handbuch 9).
7. **Review-Befunde** sind als Blocker, Major oder Minor klassifiziert. Blocker und Major werden vor dem Merge behoben (Handbuch 9.5).
8. **CI ist Merge-Gate.** Kein Merge mit roten, fehlenden oder übersprungenen Checks (Handbuch 10).
9. **Squash-Merge**, danach wird der Branch gelöscht.
10. **Definition of Done** gemäss Handbuch 11: Akzeptanzkriterien erfüllt, Tests grün, keine ungeprüften Egress- oder Loggingpfade, Security Review, Doku und Runbook aktualisiert, nachvollziehbare Versionierung, kein produktiver Deploy ohne Freigabe, keine verbotenen Claims.
11. **Architekturentscheide** als ADR nach [Vorlage](docs/adr/ADR-000-vorlage.md) (Handbuch 13).
12. **Im Zweifel sicher blockieren** und ein Issue eröffnen, kein Workaround. Widersprüche zur Spezifikation werden dokumentiert, nicht stillschweigend aufgelöst.

## Sprache

Dokumentation, Issues und PR-Beschreibungen auf Deutsch in Schweizer Rechtschreibung («ss» statt scharfem S, Umlaute normal). Code, Bezeichner, Kommentare im Code, Commit-Subjects und PR-Titel auf Englisch.

## KI-Agenten

Agenten arbeiten in einer festen Rolle und über Pull Requests wie alle anderen. Der Reviewer-Agent ist nie der Autor-Agent. Agenten haben keine Produktionsrechte; Releases, Deployments und Lockerungen gibt ein Mensch frei (Handbuch 15).

## Lokale Vorprüfung

Vor «Ready for review»: Format, Lint, Typprüfung und Tests lokal ausführen, soweit für den geänderten Bereich vorhanden. Derzeit läuft in der CI die Hygieneprüfung:

```bash
python3 scripts/check_repo_hygiene.py
```

Dazu kommen die Python- und Web-Prüfungen aus dem README (Abschnitt «Entwicklung») und das Lieferketten-Gate (Secret-Scan, Abhängigkeitsprüfung, SBOM mit Lizenzprüfung, SAST). Dessen lokale Befehle stehen in [`docs/infrastructure/lieferketten-gate.md`](docs/infrastructure/lieferketten-gate.md), Abschnitt 8. Weitere Prüfschritte kommen mit dem Aufbau der Pipeline hinzu (Infrastrukturplanung, Abschnitt 8).

## Offene Punkte und Entscheidungen für den Auftraggeber

Die offenen Entscheide zum Entwicklungsprozess (Freigabemodell für Merges, GitHub-Identitäten, Sichtbarkeit, Meldeweg, Lizenz und externe Beiträge) stehen mit Optionen und Empfehlung im Handbuch, Abschnitt 19. Für dieses Dokument direkt relevant ist Nr. 6: Solange die Lizenz offen ist, bleibt die Regel «keine externen Code-Beiträge» ein Vorschlag.

## Auswirkungen auf das Backlog

Siehe Handbuch, Abschnitt 20 (PROC-01 bis PROC-11). Dieses Dokument wird mit PROC-02 (Repository-Einstellungen) und nach dem Lizenzentscheid aktualisiert.
