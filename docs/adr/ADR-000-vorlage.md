# ADR-000: Vorlage für Architekturentscheide

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Engineering Manager · Bezug: Master-Spezifikation v0.2

> **Verwendung:** Diese Datei kopieren nach `docs/adr/ADR-0NN-kurztitel.md` (Kurztitel deutsch, Kleinbuchstaben, Bindestriche), alles oberhalb der Trennlinie löschen, Titel und Kopfzeile anpassen und alle Hinweise in runden Klammern ersetzen. Ablauf, Nummernvergabe und Status stehen im [Engineering-Handbuch](../process/engineering-handbuch.md), Abschnitt 13. Pflichtinhalt laut Master v0.2 §02: Alternativen, Trade-offs, Entscheidung, Owner und Validierung.
>
> **Öffentliches Repository:** keine Preise, Kosten, Kundennamen, Personennamen oder Betriebsdetails. Kosten gehören ins interne Dokument; hier genügt «siehe internes Dokument, nicht im Repo». Aussagen über Drittprodukte (Versionen, Lizenzen, Funktionen) brauchen eine Quelle mit URL und Abrufdatum oder die Kennzeichnung «UNVERIFIZIERT (Modellwissen)». Beispiele ausschliesslich synthetisch.

---

# ADR-0NN: (Titel als Entscheidungsfrage oder Kurzbezeichnung)

Version 0.1 (Entwurf Konzeptionsphase) · (Datum) · Team Gateway AI — (Fachrolle des ADR-Owners) · Bezug: Master-Spezifikation v0.2

## Status

| Feld | Wert |
|---|---|
| Status | (geplant, Entwurf, Angenommen, Abgelehnt, Ersetzt durch ADR-0NN, Veraltet) |
| Datum des Entscheids | (Datum oder «offen») |
| Ticket | (z. B. ARCH-01) |
| Ersetzt / ersetzt durch | (ADR-0NN oder «–») |
| Abhängige ADRs | (ADR-0NN oder «–») |

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | (Fachrolle, z. B. Software-Architekt; keine Personennamen) |
| Beteiligte Fachrollen | (z. B. Security Engineer, Privacy Engineer) |
| Annahme durch | (Chefarchitekt/PO; Owner LeLu KLG bei Entscheiden, die die Spezifikation dem Auftraggeber zuweist) |

## Kontext

(Welche Frage ist zu entscheiden und warum jetzt? Welche Stellen der Spezifikation sind betroffen, im Format «Master v0.2 §NN Abschnitt»? Welche Anforderungen (IDs), Invarianten (INV-nn), Gaps (GAP-…) und Risiken (RISK-…) hängen daran? Welche Randbedingungen und Annahmen gelten? Annahmen ausdrücklich als ANNAHME kennzeichnen.)

## Entscheidungstreiber

(Kriterien, an denen die Optionen gemessen werden, in der Reihenfolge ihres Gewichts. Sicherheitsinvarianten stehen vor Produkt- und Komfortkriterien.)

1. (Kriterium)
2. (Kriterium)

## Optionen

(Mindestens zwei echte Alternativen. «Nichts tun» oder «später entscheiden» ist eine zulässige Option, wenn sie realistisch ist.)

### Option A: (Bezeichnung)

(Kurzbeschreibung in drei bis sechs Sätzen.)

### Option B: (Bezeichnung)

(Kurzbeschreibung.)

### Option C: (Bezeichnung, falls vorhanden)

(Kurzbeschreibung.)

## Trade-offs

| Kriterium | Option A | Option B | Option C |
|---|---|---|---|
| Sicherheit und Invarianten | | | |
| Datenschutz | | | |
| Aufwand und Komplexität | | | |
| Betrieb (SaaS und On-Prem) | | | |
| Umkehrbarkeit | | | |
| (weiteres Kriterium) | | | |

(Je Option die wichtigsten Vor- und Nachteile in Worten. Kosten nur qualitativ; Zahlen stehen im internen Dokument.)

## Entscheid

(Gewählte Option und Begründung in wenigen Sätzen: Warum diese, warum nicht die anderen? Solange nicht entschieden ist: «Empfehlung» statt «Entscheid» schreiben und den Status auf «Entwurf» lassen. Bei zweistufigen ADRs: zuerst Vorgehen und Entscheidungskriterium, die Wahl wird nach der Messung nachgetragen.)

## Validierung

(Wie wird überprüft, dass der Entscheid trägt? Messung, Spike, Test oder Review mit Abnahmekriterium, zuständiger Fachrolle und Ticket. Was würde den Entscheid widerlegen und eine Neubeurteilung auslösen?)

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| | | | | (offen / erfüllt am … / nicht erfüllt) |

## Konsequenzen

**Positiv:** (Was wird einfacher oder sicherer?)

**Negativ und Restrisiken:** (Was wird schwieriger? Welche Risiken bleiben? Verweis auf RISK-IDs.)

**Folgearbeiten:** (Betroffene Module, Dokumente, Runbooks, Tests, Invarianten; nötige Migrationen.)

**Auswirkungen auf Sicherheit und Datenschutz:** (Neue oder geänderte Datenflüsse, Vertrauensgrenzen, Egress, Logging; oder «keine, weil …».)

## Quellen

(Nummerierte Liste mit URL und Abrufdatum; nicht Prüfbares als «UNVERIFIZIERT (Modellwissen)».)

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| (1) | | | |

(Falls keine: «Keine».)

## Auswirkungen auf das Backlog

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| | | | |

(Falls keine: «Keine».)
