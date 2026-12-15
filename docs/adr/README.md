# Architekturentscheide (ADR) — Index

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Engineering Manager · Bezug: Master-Spezifikation v0.2

## Zweck

Dieses Verzeichnis enthält die Architecture Decision Records von Gateway AI. Ein ADR hält einen Architekturentscheid mit Kontext, Optionen, Trade-offs, Entscheid, Owner, Validierung und Konsequenzen fest. Master v0.2 §02 «ADRs (vor Build)» verlangt ADR-001 bis ADR-008 vor Beginn der Umsetzung; Master v0.2 §12 «Erster Sprint» erwartet sie als Entwürfe.

- Vorlage: [ADR-000-vorlage.md](ADR-000-vorlage.md)
- Ablauf, Nummernvergabe, Review und Annahme: [Engineering-Handbuch](../process/engineering-handbuch.md), Abschnitt 13

## Regeln in Kürze

1. Ein ADR pro Entscheid, Dateiname `ADR-0NN-kurztitel.md`.
2. ADRs entstehen und ändern sich ausschliesslich über Pull Requests.
3. ADR-001 bis ADR-008 sind durch die Spezifikation belegt. Weitere Nummern vergibt der Integrator fortlaufend; Nummern werden nie wiederverwendet.
4. Ein angenommener ADR wird inhaltlich nicht umgeschrieben. Eine neue Entscheidung ist ein neuer ADR, der den alten ersetzt; zulässig bleiben Statuswechsel und der Nachtrag des Validierungsergebnisses.
5. Entscheide, die die Spezifikation dem Auftraggeber zuweist (Hosting-Anbieter, Identitätsprovider und weitere, siehe Master v0.2 «Entscheidungen, die der Auftraggeber noch bestätigen muss»), nimmt der Owner LeLu KLG an.
6. Das Repository ist öffentlich: keine Preise, Kosten, Kundennamen, Personennamen oder Betriebsdetails in ADRs.

## Status

| Status | Bedeutung |
|---|---|
| geplant | Nummer und Thema reserviert, noch kein Dokument |
| Entwurf | Dokument liegt vor, Review oder Entscheid ausstehend |
| Angenommen | Entscheid gefällt und verbindlich |
| Abgelehnt | geprüft und verworfen; bleibt zur Nachvollziehbarkeit erhalten |
| Ersetzt durch ADR-0NN | durch einen späteren ADR abgelöst |
| Veraltet | nicht mehr anwendbar, ohne Nachfolger |

## Index ADR-001 bis ADR-008

Themen gemäss Master v0.2 §02 «ADRs (vor Build)». Die Spalte «ADR-Owner» ist ein Vorschlag nach Fachrolle (Team Charter, Abschnitt 6) und folgt der Zuordnung in `docs/architecture/architekturvalidierung.md`, Abschnitt 11. Die Dateinamen sind vorgesehen; die Dateien existieren noch nicht.

| ADR | Thema laut Spezifikation | Vorgesehene Datei | ADR-Owner (Vorschlag) | Entscheid des Auftraggebers nötig | Status |
|---|---|---|---|---|---|
| ADR-001 | Monolith (modularer Monolith für API, Control Plane und Privacy Engine) | `ADR-001-modularer-monolith.md` | Software-Architekt | nein | geplant |
| ADR-002 | IdP (Identitätsprovider) | `ADR-002-identitaetsprovider.md` | Security Engineer | ja (Identitätsprovider) | geplant |
| ADR-003 | Lokale Inferenzadapter, Modellqualität, Modelllizenzen und Laufzeit | `ADR-003-lokale-inferenz.md` | Local-AI/ML Engineer | nein | geplant |
| ADR-004 | Hosting und Provider-Verträge | `ADR-004-hosting-provider-vertraege.md` | DevOps/Platform Engineer | ja (Hosting-Anbieter, Vertragsgestaltung) | geplant |
| ADR-005 | RLS und DB-Rollen | `ADR-005-rls-db-rollen.md` | Datenbank-Architekt | nein | geplant |
| ADR-006 | Auditintegrität | `ADR-006-auditintegritaet.md` | Datenbank-Architekt, Security Engineer | nein | geplant |
| ADR-007 | Schlüsselmanagement | `ADR-007-schluesselmanagement.md` | Security Engineer | nein | geplant |
| ADR-008 | Offline-Deployment | `ADR-008-offline-deployment.md` | DevOps/Platform Engineer | nein | geplant |

Hinweise:

- ADR-003 hängt vom Modellbenchmark ab (Master v0.2 §03 «Modellvergleich vor Pilot»). Er wird zweistufig geführt: zuerst Vorgehen und Entscheidungskriterien, die Modellwahl wird nach dem Benchmark nachgetragen (Handbuch, Abschnitt 13).
- Die Spalte «Entscheid des Auftraggebers nötig» stützt sich auf die Liste im Kopfteil der Spezifikation; sie sagt nichts über weitere Abstimmungen im Einzelfall.
- Weitere ADR-Kandidaten ab ADR-009 sind in den Dokumenten der Fach-Tracks vorgeschlagen (unter anderem `docs/architecture/architekturvalidierung.md`, Abschnitt 11). Sie werden erst in diesen Index aufgenommen, wenn der Integrator die Nummern bei der Zusammenführung der Tracks endgültig vergeben hat.

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Wer nimmt ADRs an? | (a) Chefarchitekt/PO für alle, Owner nur für die ihm zugewiesenen Entscheide; (b) Owner für alle ADR-001 bis ADR-008 | (a) |
| 2 | Identitätsprovider (ADR-002) und Hosting-Anbieter (ADR-004) | Optionen werden im jeweiligen ADR vorgelegt; Kosten im internen Dokument | Entscheid vor Beginn der Implementierung, da beide ADRs sonst nicht angenommen werden können |
| 3 | Reihenfolge und Frist für ADR-001 bis ADR-008 | (a) alle als Entwurf bis zum Phase-Gate; (b) nur die für das erste Inkrement nötigen (001, 002, 003 Stufe 1, 005) bis zum Phase-Gate, übrige vor dem jeweiligen Ticket | (a), entspricht Master v0.2 §12 «Erster Sprint» |

## Auswirkungen auf das Backlog

- ARCH-01 (Master v0.2 §11) erstellt ADR-001 bis ADR-008 nach dieser Vorlage; je ADR ein Ticket vom Typ `type:adr`.
- Für die im ADR genannte Validierung (Messung, Spike, Test) entsteht je ein Folgeticket im zuständigen Epic.
- Nach der Zusammenführung der Tracks ergänzt der Integrator diesen Index um die ADRs ab ADR-009.
