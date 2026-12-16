# Architekturentscheide (ADR) — Index

Version 0.1 (Entwurf Konzeptionsphase) · 15.12.2026 · Team Gateway AI — Engineering Manager · Bezug: Master-Spezifikation v0.2

## Zweck

Dieses Verzeichnis enthält die Architecture Decision Records von Gateway AI. Ein ADR hält einen Architekturentscheid mit Kontext, Optionen, Trade-offs, Entscheid, Owner, Validierung und Konsequenzen fest. Master v0.2 §02 «ADRs (vor Build)» verlangt ADR-001 bis ADR-008 vor Beginn der Umsetzung; Master v0.2 §12 «Erster Sprint» erwartet sie als Entwürfe.

- Vorlage: [ADR-000-vorlage.md](ADR-000-vorlage.md) (ADR-000 «Vorlage für Architekturentscheide», Status: Vorlage, kein Entscheid)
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

Zusätzlich in den Dateien verwendete Statuswerte (Nachtrag zu ADR-001 W-10):

| Status in der Datei | Bedeutung |
|---|---|
| Angenommen (Team), vorbehaltlich Freigabe am Phasentor | vom Team entschieden und Grundlage der Umsetzung; Freigabe durch Chefarchitekt/PO am Phasentor 1 offen |
| Angenommen (Team) für D1 | gilt nur für den Demo-Schnitt D1 (Charter §13); Bestätigung durch den Owner liegt vor, wenn die Datei sie nennt (ADR-023: 15.12.2026) |
| Angenommen (Team) Stufe 1, Stufe 2 nach Benchmark | zweistufiger ADR: Vorgehen und Kriterien sind entschieden, die Wahl wird nach der Messung nachgetragen |
| Vorgeschlagen - Entscheid des Inhabers ausstehend | Empfehlung liegt vor; der Entscheid ist dem Owner LeLu KLG vorbehalten (entspricht «Entwurf») |

## Index ADR-001 bis ADR-008

Themen gemäss Master v0.2 §02 «ADRs (vor Build)». Titel, ADR-Owner und Status sind aus den Dateien übernommen (Stand 15.12.2026, ADR-004: 16.12.2026); massgebend ist jeweils die Zeile «Status» der Statustabelle im ADR.

| ADR | Titel (laut Datei) | Datei | ADR-Owner (laut Datei) | Entscheid des Auftraggebers nötig | Status (laut Datei) |
|---|---|---|---|---|---|
| ADR-001 | Modularer Monolith (Schnitt, Modulgrenzen, Kriterien für eine Aufteilung) | [ADR-001-modularer-monolith.md](ADR-001-modularer-monolith.md) | Software-Architekt | nein | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| ADR-002 | Identitätsprovider und OIDC-Anbindung | [ADR-002-identitaetsprovider.md](ADR-002-identitaetsprovider.md) | Security Engineer | ja (Produktwahl) | Vorgeschlagen - Entscheid des Inhabers ausstehend |
| ADR-003 | Lokale Inferenz: Detector-Port, Inferenzadapter, Laufzeit, Modellqualität und Modelllizenzen | [ADR-003-lokale-inferenz.md](ADR-003-lokale-inferenz.md) | Local-AI/ML Engineer | nein | Angenommen (Team) Stufe 1, Stufe 2 nach Benchmark |
| ADR-004 | Hosting und Provider-Verträge (Hosting-Kategorie der Variante A, Vertragspartei der externen Anbieter) | [ADR-004-hosting-provider-vertraege.md](ADR-004-hosting-provider-vertraege.md) | DevOps/Platform Engineer | ja (Hosting-Kategorie, Vertragspartei der externen Anbieter) | Vorgeschlagen - Entscheid des Inhabers ausstehend |
| ADR-005 | Row-Level-Security und Datenbankrollen | [ADR-005-rls-db-rollen.md](ADR-005-rls-db-rollen.md) | Datenbank-Architekt | nein | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| ADR-006 | Integrität des Audit-Protokolls | [ADR-006-auditintegritaet.md](ADR-006-auditintegritaet.md) | Datenbank-Architekt und Security Engineer | nein | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| ADR-007 | Schlüsselmanagement für Anbieter-Schlüssel, Gateway-API-Schlüssel und Pepper | [ADR-007-schluesselmanagement.md](ADR-007-schluesselmanagement.md) | Security Engineer | teilweise: KMS- bzw. Secret-Store-Anbieter (E3, zusammen mit ADR-004) | E3: Vorgeschlagen - Entscheid des Inhabers ausstehend; Teilentscheide E1, E2, E4 bis E14: Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| ADR-008 | Offline- und On-Premises-Bereitstellung (Variante B) | [ADR-008-offline-deployment.md](ADR-008-offline-deployment.md) | DevOps/Platform Engineer | teilweise: Kundenvariante, Betriebsmodell, Lizenz- und Supportmodell | Vorgeschlagen - Entscheid des Inhabers ausstehend |

Hinweise:

- ADR-003 wird zweistufig geführt (Master v0.2 §03 «Modellvergleich vor Pilot»; Handbuch, Abschnitt 13): Stufe 1 legt Detector-Port, Inferenzadapter, Laufzeit und Abnahmekriterien fest; die Modellwahl wird nach dem Benchmark (LAI-02) als Validierungsergebnis nachgetragen.
- Die Spalte «Entscheid des Auftraggebers nötig» folgt der Zeile «Annahme durch» der Dateien. Für ADR-007 und ADR-008 weicht das vom früheren Indexstand («nein») ab; massgebend ist die Datei.
- Mehrere ADRs tragen zusätzlich die Kopfzeile der Feinkonzept-Dokumente («Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide)» bzw. «Status: Entwurf», Charter §10 Ziffer 3), obwohl ihre Statustabelle «Angenommen» nennt. Der Index übernimmt die Statustabelle; der Integrator vereinheitlicht die Kopfzeilen.

## Index ab ADR-009

Nummern ab ADR-009 vergibt der Integrator (Regel 3). Die Tabelle führt alle vorhandenen Dateien; die Nummern folgen der Zuordnung in ADR-014 W-2. Titel, ADR-Owner und Status sind aus den Dateien übernommen (Stand 15.12.2026, ADR-025: 16.12.2026).

| ADR | Titel (laut Datei) | Datei | ADR-Owner (laut Datei) | Status (laut Datei) |
|---|---|---|---|---|
| ADR-010 | Frontend-Architektur: Einzelseiten-Anwendung mit Sitzung im Gateway | [ADR-010-frontend-architektur.md](ADR-010-frontend-architektur.md) | Frontend-Architekt | Angenommen (Team); Phasentor 1 vom Owner am 15.12.2026 bestätigt |
| ADR-011 | Zähler und Limits: Valkey oder Redis gegenüber Datenbank hinter `CounterPort`, On-Premises-Variante | [ADR-011-zaehler-und-limits.md](ADR-011-zaehler-und-limits.md) | Chefarchitekt (Rolle Software-Architekt) | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| ADR-014 | Python-Toolchain, Monorepo-Struktur und Datenschutz-Kern als reine Bibliothek mit Ports | [ADR-014-python-toolchain-monorepo.md](ADR-014-python-toolchain-monorepo.md) | Chefarchitekt (Rolle Software-Architekt) | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| ADR-015 | Regel-Engine, Laufzeitsicherheit der Muster und Normalisierung mit Offset-Abbildung | [ADR-015-regel-engine.md](ADR-015-regel-engine.md) | Chefarchitekt | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| ADR-016 | Sprachbehandlung DE/EN/FR mit Italienisch als Ausbau | [ADR-016-sprachbehandlung.md](ADR-016-sprachbehandlung.md) | Chefarchitekt | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| ADR-017 | Antwortfilter und Platzhalter ohne Re-Identifikation im MVP | [ADR-017-antwortfilter-und-platzhalter.md](ADR-017-antwortfilter-und-platzhalter.md) | Chefarchitekt | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| ADR-018 | Mehranbieter-Routing mit Modell-Alias, Regionsangabe und ohne stillen Fallback | [ADR-018-mehranbieter-routing.md](ADR-018-mehranbieter-routing.md) | Chefarchitekt | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| ADR-019 | Beobachtbarkeit mit Metadaten-Erlaubnisliste und ohne Rohtext | [ADR-019-beobachtbarkeit-ohne-rohtext.md](ADR-019-beobachtbarkeit-ohne-rohtext.md) | Chefarchitekt; fachlich Security Engineer und DevOps/Platform Engineer | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| ADR-023 | Abweichungen des Demo-Schnitts D1 von der Spezifikation | [ADR-023-abweichungen-demo-d1.md](ADR-023-abweichungen-demo-d1.md) | Chefarchitekt | Angenommen für D1, vom Owner am 15.12.2026 bestätigt |
| ADR-024 | Abdeckung der offiziellen Desktop- und Mobile-Apps (keine TLS-Interception im MVP) | [ADR-024-desktop-apps-durchsetzung.md](ADR-024-desktop-apps-durchsetzung.md) | Chefarchitekt | Vorgeschlagen, Entscheid des Owners offen |
| ADR-025 | Lizenz und Abrechnung im ersten bezahlten Pilot | [ADR-025-pilot-lizenz-abrechnung.md](ADR-025-pilot-lizenz-abrechnung.md) | Software-Architekt | Vorgeschlagen - Entscheid des Inhabers ausstehend |

Nummern ohne Datei, auf die vorhandene ADRs verweisen (Status «geplant», Thema laut Verweis):

| ADR | Thema laut Verweis | Verwendet in | Bemerkung |
|---|---|---|---|
| ADR-009 | Fundstellen des Klassifikators | ADR-003, ADR-014, ADR-015 | ADR-002 und ADR-005 verwenden die Nummer für «Frontend und Web-Session»; dieses Thema behandelt ADR-010 |
| ADR-012 | Anbieter-Adapter | ADR-011, ADR-014 | ADR-018 W1: Adapterzuschnitt und Routing entscheidet ADR-018; ob ADR-012 als eigene Nummer bleibt, entscheidet der Integrator |
| ADR-013 | Platzhalter (ADR-014, ADR-015) bzw. Audit-Ereignismodell (ADR-006, ADR-019) | ADR-006, ADR-014, ADR-015, ADR-019 | Doppelbelegung; der Integrator vergibt eine der beiden Bedeutungen neu |
| ADR-020 | Testarchitektur | ADR-016, ADR-017, ADR-018 | – |
| ADR-021 | Basisversionen | ADR-005 (Kandidat) | ADR-014 W-2: braucht eine Nummer durch den Integrator |
| ADR-022 | dedizierte Data Plane | ADR-001 (offener Punkt 3) | ADR-001 empfiehlt, das Thema in ADR-001 aufgehen zu lassen |

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Wer nimmt ADRs an? | (a) Chefarchitekt/PO für alle, Owner nur für die ihm zugewiesenen Entscheide; (b) Owner für alle ADR-001 bis ADR-008 | (a) |
| 2 | Identitätsprovider (ADR-002) und Hosting-Anbieter (ADR-004) | Optionen werden im jeweiligen ADR vorgelegt; Kosten im internen Dokument | Entscheid vor Beginn der Implementierung, da beide ADRs sonst nicht angenommen werden können; ADR-004 zweistufig: Kategorie und Vorgehen bis G-R0, Anbieterwahl nach INFRA-02 als Validierungsergebnis, vor OPS-01 (ADR-004, offener Punkt 7) |
| 3 | Reihenfolge und Frist für ADR-001 bis ADR-008 | (a) alle als Entwurf bis zum Phase-Gate; (b) nur die für das erste Inkrement nötigen (001, 002, 003 Stufe 1, 005) bis zum Phase-Gate, übrige vor dem jeweiligen Ticket | (a), entspricht Master v0.2 §12 «Erster Sprint»; ADR-004 liegt seit 16.12.2026 als Entwurf vor |
| 4 | Doppelt belegte und ungenutzte Nummern ab ADR-009 | (a) Integrator bereinigt beim Zusammenführen der Tracks; (b) Nummern bleiben wie in den Dateien | (a); Liste siehe «Index ab ADR-009» |

## Auswirkungen auf das Backlog

- ARCH-01 (Master v0.2 §11) erstellt ADR-001 bis ADR-008 nach dieser Vorlage; je ADR ein Ticket vom Typ `type:adr`. ADR-004 liegt seit 16.12.2026 als Entwurf vor; der Entscheid des Inhabers steht aus.
- Für die im ADR genannte Validierung (Messung, Spike, Test) entsteht je ein Folgeticket im zuständigen Epic; für ADR-003 Stufe 2 ist das LAI-02.
- Der Integrator bereinigt die Nummern aus «Index ab ADR-009» (ADR-009, ADR-012, ADR-013, ADR-021, ADR-022), korrigiert die Verweise in den betroffenen Dokumenten und hält diesen Index bei jeder neuen ADR-Datei nach.
