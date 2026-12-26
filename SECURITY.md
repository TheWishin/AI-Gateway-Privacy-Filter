# Sicherheitsrichtlinie Gateway AI

Version 0.2 (Entwurf Konzeptionsphase) · 22.12.2026 · Team Gateway AI — Engineering Manager · Bezug: Master-Spezifikation v0.2

## Status der Software

Gateway AI ist **Vorab-Software**: Es gibt eine Beta zum Testen mit erfundenen Daten, aber keine geprüfte oder zertifizierte Lösung.

- Es besteht **keine Zertifizierung**, und es wird keine behauptet.
- Ein unabhängiger Security-Review und ein Pentest sind vor einem Pilotbetrieb vorgesehen (Master v0.2 §04, §10) und noch nicht erfolgt.
- Es wird weder vollständige Erkennung vertraulicher Inhalte noch automatische Rechtskonformität zugesichert. Pseudonymisierte Daten können personenbezogen bleiben.
- Zum Stand dieses Dokuments ist kein vom Projekt betriebener öffentlicher Dienst bekannt, gegen den getestet werden dürfte. Die Beta und der Demo-Stand (Demo-Schnitt D1) sind keine Produktivsysteme: Sie laufen lokal auf dem eigenen Rechner und sind nur für erfundene Daten bestimmt.

## Unterstützte Versionen

| Version | Stand | Meldungen und Korrekturen |
|---|---|---|
| `0.1.0-beta.1` | Beta vom 22.12.2026, nur zum Testen mit erfundenen Daten | Meldungen erwünscht. Korrekturen erscheinen als neue Beta-Version. |
| Branch `main` | aktueller Entwicklungsstand | Meldungen erwünscht. Bitte den geprüften Commit-Stand angeben. |

Eine Version für den produktiven Einsatz gibt es nicht.

## Schwachstelle melden

**Bitte keine Details in öffentlichen Issues, Pull Requests oder Kommentaren.** Das Repository ist öffentlich.

**Kontaktkanal: vom Owner vor Pilot zu benennen** (Master v0.2 §04 Incident Response). Bis dahin gilt:

1. Ist im Repository die GitHub-Funktion zum privaten Melden von Schwachstellen aktiviert, erscheint unter «Security» die Schaltfläche «Report a vulnerability». Dies ist dann der bevorzugte Weg. Der Owner hat am 22.12.2026 entschieden, die Funktion einzuschalten.
2. Andernfalls eröffnen Sie ein leeres öffentliches Issue (nicht das Formular «Beta-Rückmeldung») **ohne technische Details** mit der Bitte um einen vertraulichen Kontakt. Der Owner meldet sich mit einem geeigneten Kanal.

Eine Meldung sollte enthalten:

- betroffene Datei, Komponente oder Dokumentstelle und die Version oder den Commit-Stand;
- Beschreibung der Auswirkung und der Voraussetzungen;
- Schritte zur Reproduktion mit **ausschliesslich synthetischen Daten**;
- gegebenenfalls einen Vorschlag zur Behebung.

Bitte senden Sie **keine echten personenbezogenen Daten, keine echten Schlüssel oder Tokens und keine vertraulichen Dokumente** mit, auch nicht als Beleg.

## Was nach einer Meldung geschieht

Verbindliche Reaktionsfristen sind noch nicht festgelegt; sie werden vom Owner vor dem Pilot bestimmt. Vorgesehener Ablauf (Entwurf, keine Zusage):

1. Eingangsbestätigung über den vertraulichen Kanal.
2. Prüfung und Einstufung durch die Rolle Security Engineer.
3. Behebung über einen vertraulich vorbereiteten Pull Request mit Security-Review; Regressionstest mit synthetischer Fixture.
4. Abgestimmte Veröffentlichung: Hinweis im Changelog (Rubrik «Sicherheit») nach der Behebung. Auf Wunsch wird die meldende Person genannt.

Es besteht derzeit kein Prämienprogramm. Rechtliche Zusicherungen gegenüber Meldenden sind nicht Teil dieses Entwurfs und werden vor dem Pilot juristisch geprüft.

## Geltungsbereich

| Im Geltungsbereich | Nicht im Geltungsbereich |
|---|---|
| Code, Konfiguration und Workflows in diesem Repository | Dienste und Produkte Dritter (Modellanbieter, Identitätsanbieter, Hosting, GitHub) |
| Konzeptdokumente, soweit sie eine unsichere Umsetzung vorgeben | Tests gegen Systeme, die Ihnen nicht gehören oder für die keine ausdrückliche Erlaubnis vorliegt |
| Versehentlich veröffentlichte Secrets oder echte Daten im Repository | Social Engineering, physische Angriffe, Lasttests |

Besonders relevant sind Hinweise auf Verletzungen der Sicherheitsinvarianten des Projekts (`docs/security/sicherheitsinvarianten.md`): ungeprüfter Abfluss von Text an ein Modellziel, Rohtexte in Logs oder Fehlermeldungen, Umgehung der Mandantentrennung, Verhalten, das im Fehlerfall nicht sperrt.

## Bekannte Grenzen

Das Produkt kontrolliert nur den Verkehr, der durch das Gateway läuft. Es verhindert keine direkte Nutzung externer KI-Dienste und keine semantisch unerkannten Geheimnisse (Master v0.2 §04 Grenzen). Solche konzeptbedingten Grenzen sind keine Schwachstellen im Sinn dieser Richtlinie; Hinweise auf missverständliche Aussagen dazu in der Dokumentation sind dennoch willkommen.

## Für Teammitglieder

Der Umgang mit versehentlich veröffentlichten Secrets, intern entdeckten Schwachstellen und Sicherheitsvorfällen steht im [Engineering-Handbuch](docs/process/engineering-handbuch.md), Abschnitt 14. Der technische Incident-Ablauf steht in `docs/security/threat-model.md`, Abschnitt 12.

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Kontaktkanal für Schwachstellenmeldungen | (a) privates Melden in GitHub aktivieren; (b) zusätzlich eigener Kontaktkanal; (c) offen lassen bis zum Pilot | (a) sofort, (b) vor dem Pilot |
| 2 | Verantwortliche für die Bearbeitung von Meldungen und Vorfällen | Benennung durch den Owner (als Rolle im Repo, Personenbezug intern) | vor dem Release Candidate |
| 3 | Reaktionsfristen und Veröffentlichungsregeln | verbindliche Fristen festlegen oder als Richtwerte führen | Richtwerte bis zum Pilot, verbindlich mit den Kundenverträgen |
| 4 | Rechtliche Zusicherungen gegenüber Meldenden | mit oder ohne Zusicherung | juristische Prüfung vor dem Pilot (keine Rechtsberatung in diesem Dokument) |

## Auswirkungen auf das Backlog

- PROC-07 (Vorschlag): Sicherheitskontakt und Incident-Rollen benennen, dieses Dokument aktualisieren.
- PROC-02 (Vorschlag): privates Melden von Schwachstellen in den Repository-Einstellungen aktivieren.
- Mit jeder neuen Version: Abschnitt «Unterstützte Versionen» nachführen (Runbook `docs/runbooks/beta-release.md`, Schritt 1).
