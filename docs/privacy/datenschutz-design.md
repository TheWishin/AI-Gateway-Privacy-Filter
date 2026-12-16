# Datenschutz-Design Gateway AI (Privacy by Design und by Default)

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Privacy Engineer · Bezug: Master-Spezifikation v0.2

> **Wichtiger Hinweis.** Dieses Dokument ist ein **technischer Entwurf**. Es ist **keine Rechtsberatung** und **keine Zertifizierung** und begründet keine Aussage über Rechtskonformität. Alle rechtlichen Einordnungen sind Arbeitsannahmen eines Engineering-Teams. **Vor dem Pilot ist eine juristische Prüfung zwingend** (Ticket LEG-01, Prüfpunkte in Abschnitt 11), insbesondere zu Auslandtransfer, Branchengeheimnissen und öffentlichem Sektor (Master v0.2 §09 Einleitung). Nichts in diesem Dokument ist implementiert; alle Massnahmen haben den Status «geplant».

## 1. Zweck, Abgrenzung und Lesehilfe

Das Dokument konkretisiert Master v0.2 §09 (Swiss Privacy & Compliance Design) sowie die datenschutzrelevanten Teile aus §03 (Privacy & Policy Engine), §04 (Audit, Rollen, Incident Response), §05 (Datenmodell, Retention) und §07 (UX). Es beantwortet: Wer bearbeitet welche Personendaten in welcher Rolle, welche Daten verlassen wann welche Zone, wie setzt das Produkt die Pflichten des Schweizer Datenschutzgesetzes technisch und organisatorisch um, und was leistet es ausdrücklich nicht.

Abgrenzung: Das technische Threat Model liegt bei Track sec (`docs/security/threat-model.md`, `docs/security/sicherheitsinvarianten.md`), das Datenmodell bei Track data. Dieses Dokument nennt dort nur die Datenschutzanforderung. Die ausfüllbare DSFA-Screening-Vorlage ist ein separates Dokument (`docs/privacy/dsfa-screening-vorlage.md`).

Kennzeichnung und IDs:

- **[F]** Wortlaut gegen Fedlex geprüft, **[EU]** gegen das Amtsblatt der EU geprüft, **[EDÖB]** gegen eine Veröffentlichung des EDÖB geprüft (Quellen und Abrufdatum in Abschnitt 2). **[A]** Annahme oder Vorschlag dieses Tracks. **UNVERIFIZIERT** = nicht gegen eine Primärquelle prüfbar.
- Bestehende Anforderungen werden referenziert, nicht dupliziert: `PRV-001` bis `PRV-102`, `SEC-`, `DAT-`, `CON-`, `FR-` (Anforderungskatalog Teil A), `CMP-001` bis `CMP-027`, `UX-`, `OPS-`, `QA-` (Teil B), Tests `T01` bis `T20`, `GAP-A..`/`GAP-B..` (Gap-Analysen).
- Neu in diesem Dokument: Anforderungen `PRV-201` bis `PRV-229` (Nummernbereich 201 ff. für das Datenschutz-Design, kollisionsfrei zu Teil A; `PRV-221` bis `PRV-229` gelten für den Demo-Schnitt D1), Risiken `RISK-PRV-01` bis `-14`, Lücken `GAP-PRV-01` bis `-15`, Tests `T-PRV-01` bis `-17`, Datenflüsse `DF-01` bis `DF-14`, Zonen `Z0` bis `Z6`, Provider-Prüfpunkte `PF-01` bis `PF-16`, Kundendokumente `KD-01` bis `KD-10`, Massnahmen `TOM-01` bis `TOM-22`, juristische Prüfpunkte `JP-01` bis `JP-19`, Ticketvorschläge `DS-01` bis `DS-13`.
- Die Datenarten `D1` bis `D14` (Abschnitt 3.3) sind nicht mit dem Demo-Schnitt «D1» zu verwechseln; dieser wird immer «Demo-Schnitt D1» genannt (Abschnitt 13).

## 2. Rechtsquellen und Prüfstand

Alle Quellen wurden am 14.12.2026 abgerufen. Die Kerngehalte in Abschnitt 4 sind Zusammenfassungen des geprüften Wortlauts, keine Auslegung.

| Kürzel | Quelle und Stand | URL | Prüfweg |
|---|---|---|---|
| DSG | Bundesgesetz über den Datenschutz, SR 235.1, Stand am 7. Juli 2025 (jüngste Konsolidierung laut Fedlex-Datendienst) | https://www.fedlex.admin.ch/eli/cc/2022/491/de | Volltext der Konsolidierung 20250707 aus dem Fedlex-Filestore geladen, Art. 1–3, 5–10, 12–14, 16–28, 30–32, 60–62, 64 gelesen |
| DSV | Datenschutzverordnung, SR 235.11, Stand am 1. Dezember 2025 | https://www.fedlex.admin.ch/eli/cc/2022/568/de | Konsolidierung 20251201 geladen, Art. 1–20, 24, 26 und Anhang 1 gelesen |
| StGB | Strafgesetzbuch, SR 311.0, Stand am 1. November 2026, Art. 321 | https://www.fedlex.admin.ch/eli/cc/54/757_781_799/de | Volltext geladen |
| OR | Obligationenrecht, SR 220, Stand am 1. Oktober 2026, Art. 328b, 958f | https://www.fedlex.admin.ch/eli/cc/27/317_321_377/de | Volltext geladen |
| ArGV 3 | Verordnung 3 zum Arbeitsgesetz, SR 822.113, Stand am 1. September 2024, Art. 26 | https://www.fedlex.admin.ch/eli/cc/1993/2553_2553_2553/de | Volltext geladen |
| DSGVO | Verordnung (EU) 2016/679, Fassung Amtsblatt L 119 vom 4.5.2016 (ohne spätere Berichtigungen) | https://eur-lex.europa.eu/eli/reg/2016/679/oj | EUR-Lex war per Skript nicht abrufbar (HTTP 202 ohne Inhalt); deutscher Volltext über den Dienst des Amts für Veröffentlichungen geladen (`publications.europa.eu/resource/celex/32016R0679`, Inhaltsaushandlung XHTML), Art. 3–5, 25, 28, 30, 32–35, 44–46, Erwägungsgrund 26 gelesen; Art. 25 und Art. 33 Abs. 1–2 in der Nachprüfung erneut abgeglichen |
| EDÖB-KI | Mitteilung «Update – Geltendes Datenschutzgesetz ist auf KI direkt anwendbar», 8. Mai 2025 | https://www.edoeb.admin.ch/de/update-geltendes-datenschutzgesetz-ist-auf-ki-direkt-anwendbar | Seite geladen |
| EDÖB-Breach | Leitfaden Meldung von Datensicherheitsverletzungen nach Art. 24 DSG, Version 1.2 vom 23.04.2025 | https://www.edoeb.admin.ch/de/leitfaden-data-breach | PDF geladen, Ziff. 1.2–1.3 gelesen |
| EDÖB-DSFA | Merkblatt zur Datenschutz-Folgenabschätzung nach Art. 22 und 23 DSG, Stand August 2023 | https://www.edoeb.admin.ch/de/datenschutz-folgenabschaetzung | PDF geladen, Ziff. 5–6, Anhänge 1–2 gelesen |
| EDÖB-TOM | Leitfaden zu den technischen und organisatorischen Massnahmen des Datenschutzes, 15. Januar 2024 | https://www.edoeb.admin.ch/de/dokumentation-datenschutz | PDF geladen, Ziff. 5.2–5.3 gelesen |
| EDÖB-Prot | Technische Empfehlungen des EDÖB für die Protokollierung gemäss Art. 4 DSV, Version 1.1 vom 15. Oktober 2026 (berücksichtigt die Änderung von Art. 4 DSV per 1. Dezember 2025) | https://www.edoeb.admin.ch/de/dokumentation-datenschutz | PDF geladen, nur Einleitung und Ziff. 1.1 gelesen; übriger Inhalt für dieses Design nicht ausgewertet |
| EDÖB-Ausland | Seite «Bekanntgabe von Personendaten ins Ausland» mit Anleitung vom 10. Mai 2023 | https://www.edoeb.admin.ch/de/bekanntgabe-von-personendaten-ins-ausland | Seite geladen |
| EDÖB-EU | Mitteilung «EU adequacy decision regarding Switzerland», 15.01.2024 | https://www.edoeb.admin.ch/en/15012024-eu-adequacy-decision-regarding-switzerland | Seite geladen |
| EuGH | Urteil C-413/23 P (EDSB gegen SRB) vom 4.9.2025, ECLI:EU:C:2025:645, Amtsblatt C/2025/5551 | https://eur-lex.europa.eu/eli/C/2025/5551/oj/eng | EUR-Lex und Curia per Skript nicht abrufbar; deutscher Urteilstext als PDF-Kopie der Sammlung der Rechtsprechung von einer Hochschul-Website geladen (https://www.uni-bamberg.de/fileadmin/datenschutz/Gerichtsentscheidungen/EuGH-Urteil_vom_04.09.2025_-_Rechtssache_C-413-23_P.pdf), Rn. 86, 111 und Tenor gelesen. Das Urteil betrifft die Verordnung (EU) 2018/1725 (EU-Organe), nicht unmittelbar die DSGVO |
| EDPB | Guidelines 01/2025 on Pseudonymisation, Konsultationsfassung Januar 2025 | https://www.edpb.europa.eu/our-work-tools/documents/public-consultations/2025/guidelines-012025-pseudonymisation_en | Ob eine Endfassung angenommen wurde, war nicht feststellbar; Inhalt nicht gelesen: **UNVERIFIZIERT** |
| Demo-Schnitt D1 | Vorgabe des Auftraggebers vom 15.12.2026 zum Umfang des Demos | internes Planungsdokument, nicht im Repo | Grundlage von Abschnitt 13; keine Rechtsquelle |

Für dieses Design wesentliche, geprüfte Punkte:

- Das DSG gilt für die Bearbeitung von Personendaten durch private Personen und Bundesorgane (Art. 2 Abs. 1 DSG [F]). Kantonale und kommunale Stellen sind dort nicht genannt; für sie ist das anwendbare Recht gesondert zu klären (JP-05).
- Der EDÖB hält fest, dass das DSG technologieneutral formuliert und auf KI-gestützte Datenbearbeitungen direkt anwendbar ist und dass Hersteller, Anbieter und Verwender Zweck, Funktionsweise und Datenquellen transparent machen müssen [EDÖB-KI].
- Pseudonymisierte Daten gelten nach dem TOM-Leitfaden des EDÖB weiterhin als Personendaten, weil das Risiko einer Re-Identifikation fortbesteht; anonymisierte Daten sind solche, die unumkehrbar verändert wurden und ohne unverhältnismässigen Aufwand keine Rückschlüsse auf eine Person zulassen [EDÖB-TOM Ziff. 5.2, 5.3]. Das Vernichten der Zuordnungstabelle (Konkordanztabelle) macht pseudonymisierte Daten nach demselben Leitfaden noch nicht anonym [EDÖB-TOM Ziff. 5.2]; das ist für die Löschung durch Entkopplung (Abschnitte 6.3, 6.5) massgebend.
- Der Auftragsbearbeiter meldet dem Verantwortlichen eine Verletzung der Datensicherheit so rasch als möglich (Art. 24 Abs. 3 DSG [F]), und zwar jede Verletzung unabhängig vom Risiko [EDÖB-Breach Ziff. 1.2].

## 3. Rollen- und Datenflussanalyse

### 3.1 Betroffene Personen

| Kürzel | Gruppe | Daten im Gateway | Bemerkung |
|---|---|---|---|
| B1 | Nutzende des Webchats (Mitarbeitende des Kunden) | Identität (OIDC-Issuer und -Subject), Mitgliedschaft, Audit- und Nutzungsmetadaten | Arbeitsverhältnis: Überwachungsverbot und Zweckbindung beachten (Art. 26 ArGV 3, Art. 328b OR [F]) |
| B2 | Dritte, die in Eingaben vorkommen (Kundschaft, Geschäftspartner, Mitarbeitende des Kunden) | Rohtext nur flüchtig; transformierter Text beim Modellanbieter; im Gateway nichts persistent | Grösste Gruppe, dem Gateway unbekannt, nicht zählbar |
| B3 | Administrierende und Auditoren des Kunden | wie B1, zusätzlich `admin_events` | – |
| B4 | Betriebs- und Supportpersonal des Betreibers | Zugriffs- und Supportprotokolle | – |
| B5 | Vertragskontakte des Kunden | Vertrags- und Rechnungsdaten ausserhalb des Produktdatenmodells | LeLu als eigener Verantwortlicher (Master v0.2 §09 Rollen) |

### 3.2 Rollen je Konstellation

Master v0.2 §09 nennt «typischerweise» den Kunden als Verantwortlichen und LeLu als Auftragsbearbeiter und verlangt, bei BYOK die tatsächlichen Rollen und die Weisungskette zu klären. Die folgende Einordnung ist eine Arbeitsannahme [A] und in JP-01 juristisch zu prüfen.

| Konstellation | Kunde | LeLu | Hosting-Anbieter | Modellanbieter | Weisungskette | Offene Rechtsfrage |
|---|---|---|---|---|---|---|
| K1 SaaS, Providervertrag durch LeLu | Verantwortlicher | Auftragsbearbeiter (Art. 9 DSG) | Unterauftragsbearbeiter | Unterauftragsbearbeiter von LeLu; braucht vorgängige Genehmigung des Kunden (Art. 9 Abs. 3 DSG, Art. 7 DSV [F]) | Kunde → LeLu → Anbieter | Anbieter als eigener Verantwortlicher für Missbrauchserkennung oder Sicherheitslogs |
| K2 SaaS, BYOK (Kunde hat eigenen Providervertrag und Schlüssel) | Verantwortlicher und Vertragspartei des Anbieters | Auftragsbearbeiter; verwahrt den Kundenschlüssel und übermittelt weisungsgemäss | Unterauftragsbearbeiter | Auftragsbearbeiter des Kunden (Annahme) | Kunde → LeLu und Kunde → Anbieter | Ob der Anbieter trotzdem als von LeLu beigezogener Dritter gilt; wer die Providerprüfung verantwortet |
| K3 On-Prem, Single-Tenant (Variante B, §08) | Verantwortlicher und Betreiber | Softwarelieferant; Auftragsbearbeiter nur, soweit Support oder Fernzugriff auf Personendaten erfolgt (Annahme) | – oder kundeneigen | wie K1 oder K2, falls externe Route freigegeben | Kunde intern | Rolle von LeLu bei Supportzugriff (GAP-PRV-03) |
| K4 Lokale Route (lokaler Generationsserver) | Verantwortlicher | In SaaS Auftragsbearbeiter, betreibt das Modell selbst | Unterauftragsbearbeiter | entfällt | Kunde → LeLu | – |
| Eigene Prozesse LeLu | Vertragspartner | Verantwortlicher für Vertrags-, Rechnungs- und Kontaktdaten (B5) | je nach Werkzeug | – | – | Abgrenzung der Betriebs- und Sicherheitslogs (eigener Zweck oder Auftrag) |

Konsequenzen für das Produkt: (1) Je Providerroute wird die Vertragspartei gespeichert und angezeigt (PRV-212, PF-01). (2) Jede Route durchläuft die Providerfreigabe unabhängig von der Konstellation; bei BYOK liefert der Kunde die Nachweise (Abschnitt 8). (3) Das lokale Klassifikationsmodell ist in keiner Konstellation ein Empfänger ausserhalb der Betreiberumgebung (PRV-013, PRV-018).

### 3.3 Dateninventar aus Datenschutzsicht

Feld- und Typdefinitionen liegen bei Track data. Die Aufbewahrungswerte sind die Startvorschläge aus Master v0.2 §05 Retention.

| ID | Datenart | Ort | Aufbewahrung | Personenbezug |
|---|---|---|---|---|
| D1 | Rohprompt, Verlauf, rohe Modellantwort | Z0, flüchtig in Z1 und Z2 | 0 Tage (DAT-039) | Ja; kann besonders schützenswerte Daten enthalten, bevor die Sperre greift |
| D2 | Treffertexte, Platzhalter-Zuordnung | Arbeitsspeicher Z1, Z2 | 0 Tage (PRV-029, PRV-089) | Ja |
| D3 | Transformierter Text | Z1 → Z6 | Gateway 0 Tage; beim Anbieter gemäss dessen Bedingungen (PF-06) | Möglich (pseudonymisiert, Kontext bleibt) |
| D4 | Request-Audit `request_events` | Z3 | 90 Tage (DAT-040) | Ja, über `actor_ref`; Verhaltens- und Inhaltsindizien |
| D5 | Admin-Audit `admin_events` | Z3 | 90 Tage (DAT-040) | Ja (B3, B4) |
| D6 | Nutzungsaggregate `usage_daily` | Z3 | 12 Monate (DAT-041) | Je Mandant, Tag und Route; bei sehr kleinen Mandanten personenbeziehbar |
| D7 | Identitäten, Mitgliedschaften, Teams | Z3 | Bis Offboarding bzw. Löschauftrag | Ja (direkt über OIDC-Subject) |
| D8 | Servicekonten, API-Key-Präfix und -Digest | Z3 | Bis Widerruf plus Auditfrist | In der Regel nein; Namen können Personen nennen |
| D9 | Policies `definition_json`, mandantenspezifische Muster | Z3 | Unveränderliche Versionen | Möglich, wenn Wörterbücher Namen enthalten (RISK-PRV-12) |
| D10 | Provider-Konfiguration, Secret-Referenzen | Z3, Secret Store | Laufzeit der Route | Nein |
| D11 | Betriebsmetriken | Z4 | Betriebsbedarf | Nein, sofern keine Mandanten- oder Personenlabels (§08 Beobachtbarkeit) |
| D12 | Technische Zugriffsprotokolle (Ingress, WAF) | Z1, Z4 | In der Spec nicht festgelegt | Möglich über IP-Adressen (GAP-PRV-06) |
| D13 | Backups, Audit-Export | Z3 | 30 Tage Backups (DAT-043); Export nicht festgelegt | Kopien von D4 bis D9 |
| D14 | Chat-Verlauf im Browser | Z0 | Bis Reload (UX-013, UX-015) | Ja, ausserhalb der Kontrolle des Gateways |

### 3.4 Zonen und Datenflüsse

```mermaid
flowchart LR
  subgraph Z0["Z0 Kundenumgebung"]
    U["Nutzende, Webchat im Browser"]
    APP["Interne Anwendung mit Servicekonto"]
    ADM["Admin, Auditor"]
  end
  subgraph Z5["Z5 Identity Provider"]
    IDP["OIDC-IdP"]
  end
  subgraph BETR["Betreiberumgebung: SaaS LeLu, On-Prem Kunde"]
    subgraph Z1["Z1 Gateway-Datenebene, nur flüchtig"]
      GW["Auth, Schema, Policy, Transformation, Egress-Check, Output-Filter"]
    end
    subgraph Z2["Z2 Lokale Inferenz, kein Egress"]
      CLS["Klassifikator"]
      GEN["Lokaler Generationsserver, optional"]
    end
    subgraph Z3["Z3 Persistenz, nur Metadaten"]
      DB[("PostgreSQL: Audit, Usage, Konfiguration")]
      BK[("Backups, Audit-Export")]
    end
    subgraph Z4["Z4 Betrieb"]
      OBS["Metriken und Alarme"]
      SUP["Support mit Kundenfreigabe"]
    end
  end
  subgraph Z6["Z6 Modellanbieter extern"]
    LLM["Freigegebener LLM-Endpunkt"]
  end
  U -->|"DF-01 Rohtext"| GW
  APP -->|"DF-01 Rohtext"| GW
  U -.->|"DF-08 Login"| IDP
  IDP -.->|"DF-08 Identitätsnachweis"| GW
  GW <-->|"DF-02, DF-03 Rohtext und Treffer im RAM"| CLS
  GW -->|"DF-04 Metadaten"| DB
  GW ==>|"DF-05 transformierter Text"| LLM
  LLM ==>|"DF-06 Antwort"| GW
  GW -->|"DF-07 gefilterte Antwort"| U
  GW -->|"DF-13 Text gemäss lokaler Policy"| GEN
  GW -->|"DF-09 Metriken ohne Inhalt"| OBS
  DB -->|"DF-10 verschlüsselt"| BK
  DB -->|"DF-11 Metadaten und Exporte"| ADM
  SUP -.->|"DF-12 befristet, nur Metadaten"| DB
```

Welche Daten verlassen wann welche Zone:

| Fluss | Von → nach | Daten | Wann und unter welcher Bedingung | Personendaten | Spec-Bezug |
|---|---|---|---|---|---|
| DF-01 | Z0 → Z1 | Rohtext inkl. Verlauf, Gateway-Token oder Session | Jede Anfrage | Ja, ungefiltert. In SaaS erreicht Rohtext die Betreiberumgebung, bevor eine Sperre greift (RISK-PRV-05) | §02 Lifecycle 1–2 |
| DF-02 | Z1 → Z2 | Normalisierter Rohtext, erlaubte Kategorien | Jede Anfrage, nur internes Netz | Ja, flüchtig | §03 Detector-Port |
| DF-03 | Z2 → Z1 | Klassifikationsresultat mit Treffertexten | Jede Anfrage | Ja, nur Arbeitsspeicher, nie geloggt (PRV-030) | §03 Detector-Port |
| DF-04 | Z1 → Z3 | Audit-Start, Egress-Entscheid, Audit-Abschluss: Allowlist-Metadaten | Vor Egress und vor Antwort (SEC-086, SEC-090) | Ja, pseudonym | §04 Audit |
| DF-05 | Z1 → Z6 | Transformierter Text, Modell-ID, Limits, Provider-Schlüssel, Verbindungsdaten des Gateways | Nur nach erfolgreicher Policy-Prüfung, Egress-Recheck, Audit-Start und bei freigegebener Route (PRV-042, CMP-021) | Möglich; Payload ohne Nutzerkennung und ohne Client-IP [A] | §02 Lifecycle 5–6, Trust Boundaries |
| DF-06 | Z6 → Z1 | Modellantwort, Usage-Zahlen | Nach DF-05 | Möglich (neu erzeugte oder halluzinierte Angaben) | §03 Output |
| DF-07 | Z1 → Z0 | Gefilterte Antwort, Entscheid, Kategorien, Policy-Version, Request-ID | Erst nach Audit-Abschluss | Ja | §02 Lifecycle 8, §06 |
| DF-08 | Z0 ↔ Z5 ↔ Z1 | OIDC-Anmeldung; persistiert werden nur Issuer und Subject | Login | Ja | §05 `identities` |
| DF-09 | Z1 → Z4 | Technische Metriken ohne Inhalte und Namen | Laufend | Nein (Soll) | §08 Beobachtbarkeit |
| DF-10 | Z3 → Z3 | Verschlüsselte Backups; Audit-Export in getrennten Speicher | Periodisch | Ja, Kopien | §04 Audit Tampering, §05 Retention |
| DF-11 | Z3 → Z0 | Audit- und Nutzungsansichten, CSV-Export, Auskunftsexport | Auf Abruf durch berechtigte Rolle, Zugriff wird protokolliert (SEC-085) | Ja | §04, §07 Audit |
| DF-12 | Z4 → Z3 | Supportzugriff auf Metadaten | Nur befristet, mit Kundengenehmigung, auditiert, keine Rohtexte (SEC-067) | Ja | §04 Rollen |
| DF-13 | Z1 → Z2 | Text gemäss eigener Policy der lokalen Route | Nur bei freigegebener lokaler Route (PRV-010) | Ja, bleibt in der Betreiberumgebung | §03 Datenklassen |
| DF-14 | Kunde ↔ LeLu | Vertrags- und Rechnungsdaten | Vertragsabwicklung, ausserhalb des Produkts | Ja (B5) | §09 Rollen |

Feststellungen: (a) Die einzige Zone ausserhalb der Betreiberumgebung, die Inhalte erhält, ist Z6, und nur über DF-05. Davon unberührt: In SaaS betreibt der Hosting-Anbieter die Infrastruktur der Betreiberumgebung, in der Rohtext flüchtig bearbeitet wird; er ist deshalb Unterauftragsbearbeiter mit möglichem Zugriff auf Inhalte (§02 Trust Boundaries: bei kompromittiertem Host keine Vertraulichkeitsgarantie). (b) Ein Schweizer Gateway bedeutet nicht Schweizer Modellverarbeitung (Master v0.2 §08 Varianten, OPS-006); der Ort von Z6 ergibt sich aus der Route. (c) Der Rohtext verlässt in SaaS die Kundenumgebung mit DF-01; die Sperre schützt vor DF-05, nicht vor DF-01. (d) Was Z6 speichert, kontrolliert das Gateway nicht technisch, sondern nur über Vertrag und Freigabeprozess. (e) Annahme [A]: Die Payload an den Anbieter enthält weder Nutzerkennung noch Client-IP; das folgt aus der allowlist-basierten Payload (§02 Lifecycle 6) und dem Verbot der Pass-through-Authorization (§04 Auth) und ist als Canary in T08 zu prüfen (Hinweis an Track QA).

## 4. Mapping DSG → Massnahme → Anforderungen und Tests

Spalte «DSGVO» nur soweit die Verordnung sachlich und räumlich anwendbar ist (Abschnitt 4.1). Kerngehalte sind gekürzt; massgebend ist der Wortlaut der Quelle.

| DSG-Norm | Kerngehalt (geprüft) | Massnahme im Produkt (T technisch, O organisatorisch) | Anforderungen und Tests | DSGVO (soweit anwendbar) |
|---|---|---|---|---|
| Art. 6 Abs. 1–2 [F] | Rechtmässig, nach Treu und Glauben, verhältnismässig | T: Deny by default, Sperre bei Unsicherheit, keine Bypass-Schaltfläche. O: Acceptable Use, Pilot nur für freigegebene Low-Risk-Workflows | PRV-009, PRV-039, PRV-083, CMP-025, QA-015; T01, T03 | Art. 5 Abs. 1 lit. a und c |
| Art. 6 Abs. 3 [F] | Bestimmter, erkennbarer Zweck; zweckkonforme Bearbeitung | T: Kein Trainings- oder Verbesserungspfad, Audit ohne Inhalte, keine Ranglisten je Person. O: Zweck je Mandant im Vertrag, Hinweis im Webchat | CMP-017, CMP-018, CON-025, CON-028, UX-009, PRV-213, PRV-218 | Art. 5 Abs. 1 lit. b |
| Art. 6 Abs. 4 [F] | Vernichten oder anonymisieren, sobald nicht mehr erforderlich | T: Rohtext 0 Tage, Fristen je Datenart, Löschaufträge, Restore wendet Löschungen erneut an | DAT-039 bis DAT-047, PRV-205, PRV-206, PRV-208; T08, T12, T-PRV-05, T-PRV-07 | Art. 5 Abs. 1 lit. e |
| Art. 6 Abs. 5 [F] | Richtigkeit | T: Transformation nur durch geprüfte Spans, Platzhalter werden erklärt, keine automatische Reidentifikation; Identität aus dem IdP | PRV-040, PRV-058, UX-025; T02 | Art. 5 Abs. 1 lit. d |
| Art. 6 Abs. 6–7 [F] | Einwilligung nur gültig, wenn informiert und freiwillig; ausdrücklich bei besonders schützenswerten Daten | T: HIGH_RISK auf externer Route gesperrt, nicht lockerbar im MVP. O: Das Produkt holt keine Einwilligungen ein; der Hinweis im Webchat ist keine Einwilligung | PRV-003, PRV-214, CON-034 | Rechtsgrundlage ist Sache des Verantwortlichen |
| Art. 7 Abs. 1–2 [F] | Datenschutz durch Technik ab der Planung; Massnahmen dem Stand der Technik und dem Risiko angemessen | T: Lokale Klassifikation, fail closed, Privacy Engine ohne Seiteneffekte, Invariantenkatalog. O: Datenschutz-Design und Threat Model in der Konzeptionsphase | PRV-012 bis PRV-048, Sicherheitsinvarianten INV-01 bis INV-42; T01 bis T20 | Art. 25 Abs. 1 |
| Art. 7 Abs. 3 [F] | Voreinstellungen beschränken die Bearbeitung auf das nötige Mindestmass | T: Default-Katalog in Abschnitt 6.1 | PRV-201 bis PRV-206, UX-013, UX-054; T-PRV-01, T-PRV-04 | Art. 25 Abs. 2 |
| Art. 8 [F], Art. 1–3 DSV [F] | Verantwortlicher **und** Auftragsbearbeiter gewährleisten risikoangemessene Datensicherheit; Schutzziele Vertraulichkeit, Verfügbarkeit, Integrität, Nachvollziehbarkeit | T und O: TOM-Katalog in Abschnitt 9.2; Wirksamkeitstests | CMP-015, CMP-016, SEC-Anforderungen Teil A; T05 bis T08, T12, T19 | Art. 32; Art. 5 Abs. 1 lit. f |
| Art. 9 Abs. 1–2 [F] | Übertragung per Vertrag, wenn der Auftragsbearbeiter nur so bearbeitet, wie es der Verantwortliche dürfte, und keine Geheimhaltungspflicht dies verbietet; Vergewisserung über die Datensicherheit | O: Auftragsbearbeitungsvertrag KD-01, TOM-Anhang KD-02, Nachweise (Testberichte, Pentest-Fixliste), Sektorprüfung im Onboarding | CMP-009, CMP-010, CMP-022, QA-020 | Art. 28 Abs. 1 und 3 (Mindestinhalte lit. a–h; das DSG nennt keine Mindestinhalte) |
| Art. 9 Abs. 3 [F], Art. 7 DSV [F] | Beizug Dritter nur mit vorgängiger Genehmigung; bei allgemeiner Genehmigung Information über Änderungen mit Widerspruchsmöglichkeit | T: Route erst nach Freigabe aktivierbar, Aktivierung durch den Mandanten. O: Unterauftragsbearbeiterliste KD-03, Änderungsmitteilung mit Vorlauf | CMP-012, CMP-019 bis CMP-021, PRV-210, PRV-211; T07, T-PRV-08 | Art. 28 Abs. 2 und 4 |
| Art. 12 [F], Art. 24 DSV [F] | Verantwortliche und Auftragsbearbeiter führen je ein Verzeichnis; Ausnahme für Unternehmen unter 250 Mitarbeitenden, ausser bei umfangreicher Bearbeitung besonders schützenswerter Daten oder Profiling mit hohem Risiko | O: Verzeichnis des Auftragsbearbeiters bei LeLu (Empfehlung: unabhängig von der Ausnahme führen). T: Exportierbarer Bearbeitungssteckbrief je Mandant | CMP-003, PRV-220 | Art. 30 Abs. 1, 2 und 5 |
| Art. 16–17 [F], Art. 8–12 und Anhang 1 DSV [F] | Bekanntgabe ins Ausland bei Angemessenheit gemäss Bundesrat, sonst geeignete Garantien (z. B. anerkannte Standarddatenschutzklauseln) oder Ausnahme | T: Feste Endpunkte, kein automatischer Regionswechsel, Route ohne dokumentierten Transfermechanismus bleibt deaktiviert; Sperre und Pseudonymisierung vor Egress als ergänzende Massnahme, kein Ersatz für Garantien. O: Zugriffsländer inkl. Support dokumentiert | SEC-020, CMP-019 bis CMP-021, OPS-006, PRV-210 bis PRV-212; T07, T-PRV-08 | Kapitel V (Art. 44–46). Für Flüsse EU → Schweiz: Angemessenheit der Schweiz am 15.01.2024 bestätigt [EDÖB-EU] |
| Art. 19–20 [F], Art. 13 DSV [F] | Verantwortlicher informiert über Identität, Zweck, Empfänger; bei Auslandbekanntgabe auch Staat und Garantien | O: Vorlage Datenschutzhinweise KD-06 für den Kunden. T: Hinweis im Webchat, Anzeige von Empfänger und dokumentierter Region je Route | UX-009, UX-016, UX-037, PRV-212, PRV-213 | Art. 5 Abs. 1 lit. a; Art. 13–14 (Hinweis) |
| Art. 21 [F] | Information bei automatisierter Einzelentscheidung mit Rechtsfolge oder erheblicher Beeinträchtigung | T: Das Gateway entscheidet über Anfragen, nicht über Personen. O: Nicht-Ziel «keine Entscheidungsautomaten» (§01), Ausschluss im Acceptable Use | CON-023, KD-07 | Art. 22 (Hinweis) |
| Art. 22–23 [F], Art. 14 DSV [F] | Verantwortlicher erstellt vorgängig eine DSFA bei möglichem hohem Risiko; Konsultation des EDÖB bei hohem Restrisiko; Aufbewahrung mindestens zwei Jahre nach Ende der Bearbeitung | O: DSFA-Screening-Vorlage mit vorbelegten Produktangaben. T: Hochrisikodaten im MVP gesperrt | CMP-024, CMP-025, CON-034 | Art. 35 (Mindestinhalt Abs. 7), Art. 36 |
| Art. 24 [F], Art. 15 DSV [F] | Verantwortlicher meldet dem EDÖB bei voraussichtlich hohem Risiko so rasch als möglich; Auftragsbearbeiter meldet dem Verantwortlichen so rasch als möglich; Mindestinhalt der Meldung | T und O: Abschnitt 10 (Incident-Extrakt, Meldevorlage, Kontakte) | CMP-004, CMP-005, CMP-007, SEC-091 bis SEC-095, PRV-215, PRV-216; T14, T-PRV-10 | Art. 33 (möglichst binnen 72 Stunden; Auftragsverarbeiter unverzüglich, Abs. 2), Art. 34 |
| Art. 25–26, 32 [F], Art. 16–18 DSV [F] | Auskunft in der Regel innert 30 Tagen; Verantwortlicher bleibt auskunftspflichtig; Auftragsbearbeiter unterstützt; Berichtigung, Löschung | T: Auskunftsexport und Entkopplung je Identität (Abschnitt 6.5) | CMP-023, PRV-207 bis PRV-209, PRV-219; T-PRV-06, T-PRV-07 | Art. 15, 17; Art. 28 Abs. 3 lit. e |
| Art. 4 DSV [F] (Fassung in Kraft seit 1. Dezember 2025) | Protokollierungspflicht für private Verantwortliche und Auftragsbearbeiter nur, wenn besonders schützenswerte Daten in grossem Umfang automatisiert bearbeitet werden oder ein Profiling mit hohem Risiko vorliegt und präventive Massnahmen nicht genügen; Protokoll gibt Aufschluss über die Identität der bearbeitenden Person (Abs. 4); Protokolle mindestens ein Jahr, getrennt vom System (Abs. 5) | Im MVP als nicht einschlägig angenommen [A], weil Hochrisikodaten ausgeschlossen sind. T: Auditfrist je Mandant bis mindestens 365 Tage konfigurierbar, Export in getrennten Speicher. Falls einschlägig: Identität nach Abs. 4 ist mit Option (a) aus 6.3 nur über die Zuordnung herstellbar, nach Entkopplung nicht mehr (JP-09) | PRV-205, SEC-049; GAP-PRV-04, JP-09 | – |
| Art. 62 DSG [F], Art. 321 StGB [F] | Strafbarkeit der Verletzung beruflicher Schweigepflicht bzw. des Berufsgeheimnisses, einschliesslich Hilfspersonen | O: Sektorprüfung je Kunde vor Vertragsschluss; im Pilot keine Geheimnisträger ohne gesonderte Prüfung | CMP-002, CMP-009; JP-05 | – |

### 4.1 Anwendbarkeit der DSGVO

Die DSGVO gilt nach Art. 3 [EU] bei Niederlassung in der Union oder wenn sich die Bearbeitung auf das Anbieten von Waren oder Dienstleistungen an Personen in der Union oder auf die Beobachtung ihres Verhaltens bezieht. Ob das für einen Kunden oder für LeLu zutrifft, ist je Kunde zu klären (CMP-006). Technische Folge [A]: Der Mandant erhält ein Merkmal «DSGVO anwendbar» (Onboarding-Angabe), das die Dokumentvariante (KD-01 mit Mindestinhalten nach Art. 28 Abs. 3), den Text der Incident-Meldung (72-Stunden-Hinweis) und den Bearbeitungssteckbrief steuert. Das Merkmal ändert keine Sicherheitsfunktion; die Schutzmassnahmen sind für alle Mandanten gleich.

## 5. Pseudonymisierung gegen Anonymisierung

### 5.1 Begriffe

Das DSG definiert beide Begriffe nicht, verwendet aber «anonymisieren» (Art. 6 Abs. 4 [F]). Nach dem TOM-Leitfaden des EDÖB bleiben pseudonymisierte Daten Personendaten; Anonymisierung setzt eine unumkehrbare Veränderung voraus, und das Entfernen des Namens genügt häufig nicht, weil weitere Angaben die Person bestimmbar machen [EDÖB-TOM Ziff. 5.2–5.3]. Die DSGVO definiert Pseudonymisierung in Art. 4 Nr. 5 und behandelt pseudonymisierte Daten, die mit Zusatzwissen zuordenbar sind, als Informationen über eine identifizierbare Person (Erwägungsgrund 26) [EU]. Der EuGH hat am 4.9.2025 (C-413/23 P, Rn. 86) festgehalten, dass pseudonymisierte Daten «nicht in jedem Fall und für jede Person» als personenbezogen zu betrachten sind, weil die Pseudonymisierung je nach Einzelfall andere Personen als den Verantwortlichen an der Identifizierung hindern kann; für die Informationspflicht ist die Identifizierbarkeit jedoch aus Sicht des Verantwortlichen im Zeitpunkt der Erhebung zu beurteilen (Rn. 111) [Urteilstext, Kopie]. Das Urteil betrifft die Verordnung (EU) 2018/1725; die Übertragung auf die DSGVO und jede Bedeutung für das DSG sind juristisch zu prüfen (JP-07). Für das Produkt heisst Rn. 111 sinngemäss: Auch wenn der Modellanbieter die Personen nicht bestimmen kann, bleibt der Kunde als Verantwortlicher verpflichtet, über den Anbieter als Empfänger zu informieren [A]. **Designentscheid [A]:** Das Produkt behandelt transformierten Text unabhängig davon durchgehend als Personendaten. Das ist die vorsichtige Annahme und entspricht der Leitplanke «Pseudonymisierte Daten können personenbezogen bleiben» (Master v0.2 Leitplanken, §09).

### 5.2 Was das Produkt leistet

| Leistung | Beschreibung | Spec-Bezug |
|---|---|---|
| Sperre | Anfragen mit **erkannten** SECRET-, HIGH_RISK-, CH_ID- oder CONFIDENTIAL-Treffern verlassen die Betreiberumgebung nicht; Unerkanntes ist davon nicht erfasst (5.3) | §03 Datenklassen; PRV-002 bis PRV-004, PRV-008 |
| Entfernen | Erkannte FINANCIAL-Angaben werden durch `[REDACTED]` ersetzt | §03 Transformation; PRV-090 |
| Ersetzen direkter Identifikatoren | Erkannte Namen und Kontaktdaten werden durch Platzhalter je Request ersetzt, z. B. `Demo Person (demo@example.test)` → `[PERSON_1] ([EMAIL_1])` | §03 Transformation; PRV-086, PRV-087 |
| Keine Zuordnungstabelle | Die Zuordnung Platzhalter → Original existiert nur im Arbeitsspeicher des Requests und wird nicht gespeichert; keine Reidentifikation im MVP | §03 Transformation; PRV-089 |
| Zweite Prüfung | Unabhängiger Egress-Recheck und Prüfung der Modellantwort | §03 Verarbeitungsstrategie; PRV-041, PRV-093 |
| Keine inhaltsabgeleiteten Kennungen | Keine Hashes von Namen oder AHV-Nummern, keine Prompt-Hashes im Audit | §03 Transformation, §04 Audit; PRV-091, SEC-084 |

### 5.3 Was das Produkt nicht leistet

- **Keine Anonymisierung.** Indirekte Merkmale (Funktion, Ort, Datum, seltene Ereignisse, Schreibstil) bleiben im Text. Es gibt keine Generalisierung, keine Aggregation und keine Prüfung der Bestimmbarkeit.
- **Keine vollständige Erkennung.** Das Startziel für kontextuelle Kategorien ist ein Recall von mindestens 90 % im synthetischen Holdout (Master v0.2 §10 Erkennungsbenchmark). Die Spec akzeptiert damit selbst, dass im Benchmark bis zu jede zehnte solche Entität unerkannt bleiben kann; für reale Texte gibt es keine Aussage (QA-012). «Ein syntaktisch korrektes Ergebnis ohne Treffer beweist keine Anonymität» (§03).
- **Keine Kontrolle über den Empfänger.** Aufbewahrung, Missbrauchslogs und Zugriffe beim Modellanbieter werden vertraglich geregelt und dokumentiert, nicht technisch verhindert.
- **Keine Rückführung.** Antworten enthalten Platzhalter; das Einsetzen der Originale erfolgt durch die Nutzenden ausserhalb des Gateways (GAP-B04).
- **Keine anonymen Metadaten.** Audit und Nutzung sind pseudonym, nicht anonym (Abschnitt 6.2).
- **Kein Schutz ausserhalb des Pfads.** Endgerät, Zwischenablage, direkte Aufrufe fremder KI-Dienste und Daten, die nicht durch das Gateway laufen, sind nicht erfasst (Master v0.2 §04 Grenzen; CON-015, CON-030).
- **Keine Rechtskonformität per Einsatz.** Das Produkt ersetzt weder Rechtsgrundlage, Vertrag, Information noch DSFA des Verantwortlichen.

### 5.4 Restrisiken

Die Einstufung (hoch, mittel, tief) ist eine fachliche Einschätzung dieses Tracks [A], nicht gemessen. Sie ist im DSFA-Screening je Anwendungsfall neu zu beurteilen.

| ID | Restrisiko | Massnahmen im Produkt | Verbleibend |
|---|---|---|---|
| RISK-PRV-01 | Re-Identifikation über Kontext im transformierten Text (Kombination indirekter Merkmale) | Low-Risk-Workflows, Sperre von CONFIDENTIAL-Mustern, Hinweis im Webchat, Schulungstext im Acceptable Use | hoch bei kleinen Personenkreisen und Einzelfallschilderungen |
| RISK-PRV-02 | Erkennungslücke: direkter Identifikator erreicht den Anbieter im Klartext (vgl. RISK-SEC-02) | Regeln plus Modell, Egress-Recheck, Benchmark als Gate, Einschränkung statt Schwellenlockerung (§10) | mittel bis hoch, abhängig vom Benchmark |
| RISK-PRV-03 | Freitext zu sensiblen Umständen ohne Namen (Gesundheit, Sozialhilfe, Strafverfahren) wird nicht als HIGH_RISK erkannt; Bekanntgabe besonders schützenswerter Daten an Dritte ist nach Art. 30 Abs. 2 lit. c DSG [F] heikel | HIGH_RISK-Sperre, `uncertain: block`, Ausschluss im Pilot-Scope; «Semantische Hochrisikodaten sind besonders unsicher» (§10) | hoch; deshalb keine Hochrisiko-Anwendungsfälle im MVP |
| RISK-PRV-04 | Metadaten als Personendaten: `actor_ref`, Zeit und Kategorienzählung ergeben ein Nutzungsprofil; eine gesperrte HIGH_RISK-Anfrage je Person ist selbst ein sensibles Indiz; kleine Teams machen Aggregate personenbeziehbar (vgl. RISK-SEC-23) | Abschnitte 6.2 bis 6.4: Allowlist, zufälliges Pseudonym, Auflösung nur protokolliert, Export ohne Akteur, Mindestgruppengrösse, kurze Fristen | mittel |
| RISK-PRV-05 | Rohtext mit Hochrisikodaten erreicht in SaaS die Betreiberumgebung, bevor die Sperre greift; flüchtige Bearbeitung durch LeLu ist technisch nicht vermeidbar | Nur Arbeitsspeicher, kein Log, Swap und Core Dumps aus (SEC-025), Acceptable Use; Alternative On-Prem (K3) | mittel; juristisch zu würdigen (JP-06) |
| RISK-PRV-06 | Speicherung beim Modellanbieter trotz «kein Prompt-Speicher» im Gateway; Anbieter bearbeitet zu eigenen Zwecken | Providerfreigabe PF-06, PF-07, PF-11; Anzeige der dokumentierten Aufbewahrung je Route | mittel, vertragsabhängig |
| RISK-PRV-07 | Zugriff aus dem Ausland (Support, Behörden) trotz dokumentierter Region; `region_claim` ist eine Angabe und technisch nicht prüfbar | PF-04, PF-05, PF-10; kein automatischer Regionswechsel | mittel bis hoch je Anbieter |
| RISK-PRV-08 | Modellantwort enthält neue oder falsche Personenangaben oder ordnet Platzhalter falsch zu | Output-Filter, Kennzeichnung als maschinell erzeugt, Verantwortung der Nutzenden | mittel |
| RISK-PRV-09 | Verknüpfbarkeit beim Anbieter: wiederholt gesendeter Verlauf und gleichbleibende Verbindungsdaten erlauben das Zusammenführen von Anfragen | Kein Nutzer-Identifikator an den Anbieter, Platzhalter nur je Request; Entscheid zur Mehrturn-Konsistenz (ADR-019) datenschutzseitig prüfen | mittel |
| RISK-PRV-10 | Originale auf dem Endgerät (Browser-RAM, Zwischenablage, Bildschirmfotos) | Kein Browser-Speicher, Warnhinweis (UX-013, UX-016), Copy nur bewusst | ausserhalb der Produktkontrolle |
| RISK-PRV-11 | Fehlverständnis: Nutzende halten «pseudonymisiert» für «anonym» und geben mehr preis | Sprachregelung 5.5, Claims-Prüfung (PRC-042), Hinweis vor erster Nutzung | mittel |
| RISK-PRV-12 | Mandantenspezifische Wörterbücher enthalten selbst Personendaten oder Geheimnisse und liegen dauerhaft in `policies.definition_json` | Hinweis im Policy-Editor, Zugriff nur für Policy-Rollen, Muster statt Namenslisten bevorzugen | tief bis mittel (GAP-PRV-09) |
| RISK-PRV-13 | IP-Adressen und technische Protokolle am Ingress ohne definierte Frist | Frist und Zweck festlegen, keine Verknüpfung mit `actor_ref` | tief (GAP-PRV-06) |
| RISK-PRV-14 | Demo-Schnitt D1: In einer Vorführung werden echte Namen, Kundendaten oder Geheimnisse eingetippt; bei aktiver echter Anbieterroute erreicht Unerkanntes den Anbieter. Die Namenserkennung ohne lokales Modell ist nur eine einfache Heuristik | Demo-Anbieter ohne Netzwerk als Standard, bewusste Aktivierung echter Routen, Warnhinweise, vorbereitete synthetische Beispieltexte (Abschnitt 13) | mittel; organisatorisch, liegt bei der vorführenden Person |

### 5.5 Sprachregelung

| Zulässig | Nicht zulässig (Master v0.2 §12 Definition of Done, §07 UX Acceptance) |
|---|---|
| «Erkannte Namen und Kontaktdaten werden vor dem Versand durch Platzhalter ersetzt.» | «anonym», «anonymisiert», «100% anonym» |
| «Die Erkennung ist nicht vollständig. Der Text kann weiterhin Rückschlüsse auf Personen zulassen.» | «erkennt alle Personendaten», «garantiert» |
| «Verarbeitungsregion gemäss Angabe des Anbieters: … (Stand …)» | «Ihre Daten bleiben in der Schweiz» ohne Nachweis je Route |
| «Technischer Entwurf, keine Zertifizierung» | «DSGVO-zertifiziert», «DSG-konform», «alle KI-Nutzung geschützt» |

## 6. Umsetzung Privacy by Design und by Default

### 6.1 Voreinstellungen (Default-Katalog)

| Einstellung | Voreinstellung | Änderbar durch | Quelle |
|---|---|---|---|
| Externe Anfrage ohne aktive, freigegebene Policy | gesperrt | niemand | §02 Lifecycle 3; PRV-084 |
| Unklassifizierter Inhalt, unsichere Treffer, unbekannte Sprache | gesperrt | nur über freigegebenen Low-Risk-Anwendungsfall (UNKNOWN) | §03; PRV-009, PRV-067, PRV-083 |
| HIGH_RISK, CH_ID, SECRET auf externer Route | gesperrt (Plattform-Minimum) | im MVP niemand (PRV-214) | §03 Datenklassen, Policy-Format |
| Providerroute | deaktiviert bis zur dokumentierten Freigabe | Betreiber gibt frei, Mandant aktiviert | §09 Providerfreigabe; CMP-021 |
| Chat-Verlauf | nur Arbeitsspeicher des Browsers, kein Serverspeicher | niemand im MVP | §07; UX-013, UX-014 |
| Zuordnung Platzhalter → Original | nicht gespeichert | niemand im MVP | §03 Transformation |
| Audit-Inhalt | nur Allowlist-Felder, kein Freitext | Erweiterung nur mit Privacy-Review (PRV-201) | §04 Audit; SEC-083 |
| Exporte und Dashboards | ohne `actor_ref`, nur aggregiert | Auflösung nur als protokollierter Einzelfall (PRV-203, PRV-204) | §07 Admin Screens; UX-029 |
| Aufbewahrung | Startwerte aus §05 (Audit 90 Tage, Nutzung 12 Monate, Backups 30 Tage), wie in PRV-205 | Mandant verkürzt oder verlängert innerhalb von Plattformgrenzen (PRV-205; Grenzen: Abschnitt 14, Punkt 6) | §05 Retention |
| Supportzugriff | aus | Mandant genehmigt befristet (SEC-067) | §04 Rollen |
| Nutzung für Training oder Produktverbesserung | aus, im MVP nicht einschaltbar | – | §09 TOM; CMP-018 |
| Drittanbieter-Analytics, Session-Replay, externe Schriften | keine | – | §07 UX Acceptance; UX-054 |
| OIDC-Angaben | nur Issuer und Subject werden gespeichert | – | §05 `identities`; DAT-008 |
| Vorschau | kein Provideraufruf, keine Persistenz | – | §06 Preview |

### 6.2 Datenminimierung im Audit

Die Allowlist aus Master v0.2 §04 ist abschliessend (SEC-083, SEC-084). Datenschutzbewertung je Feld:

| Feld | Zweck | Personenbezug und Risiko | Minimierung |
|---|---|---|---|
| `request_id` | Korrelation, Support, Incident | Zufallswert, allein kein Personenbezug | serverseitig erzeugt |
| `tenant_id` | Mandantentrennung | Bei Kleinstmandanten personenbeziehbar | RLS, kein Mandantenlabel in Metriken |
| `actor_ref` | Nachvollziehbarkeit, Auskunft, Missbrauchsabklärung | Pseudonym; mit Zuordnung direkt personenbezogen | Abschnitt 6.3 |
| Zeit | Reihenfolge, Incident-Eingrenzung | Arbeitszeit- und Nutzungsmuster | Auswertungen nur aggregiert; Tagesgranularität in Nutzungsübersichten |
| Policy-Version, Route | Reproduzierbarkeit, Empfängernachweis | gering | – |
| Entscheid, Status | Nachweis der Durchsetzung | Häufung von Sperren je Person ist ein Verhaltensindiz | kein Ranking je Person (CON-028) |
| Kategorienzählung | Nachweis, Qualitätsmessung | Inhaltsindiz; HIGH_RISK je Akteur ist sensibel (RISK-PRV-04) | nur Zähler je Kategorie, keine Typ-Feinheiten wie Diagnosegruppen, keine Texte |
| Latenz, Tokens, Kosten | Betrieb, Abrechnung | Nutzungsumfang | Abrechnung über Aggregate je Tag und Route |

Bewusst **nicht** im Audit: Treffertexte, Prompt- oder Antworttexte, Prompt-Hashes, Header, IP-Adresse, User-Agent, Querystrings, Stacktraces mit Payload, Inhalte von Fehlermeldungen des Anbieters, freie Kommentarfelder. `admin_events.safe_metadata` folgt derselben Regel mit eigener Feld-Allowlist (DAT-020).

### 6.3 Pseudonymer Actor

Die Spec lässt Ableitung, Stabilität und Auflösbarkeit offen (GAP-A19, GAP-B26). Optionen:

| Option | Beschreibung | Auskunft und Löschung | Überwachungsrisiko | Bewertung |
|---|---|---|---|---|
| (a) Zufälliges Surrogat je Mitgliedschaft | `actor_ref` ist eine Zufalls-UUID; die Zuordnung zur Identität liegt in einer getrennten Tabelle mit eigener DB-Berechtigung | Auflösung gezielt möglich; Löschen der Zuordnungszeile entkoppelt die Auditzeilen, macht sie aber nicht anonym (Zeit, Mandant, Kleinteams; EDÖB-TOM Ziff. 5.2) | begrenzt durch protokollierte Auflösung | **Empfehlung [A]** |
| (b) Schlüsselabhängiger Digest der Identitäts-ID | Keine Tabelle; Zuordnung durch Nachrechnen | Einzelne Entkopplung unmöglich, nur Schlüsselvernichtung je Mandant | wer den Schlüssel hat, kann alle auflösen | nicht empfohlen |
| (c) Periodisch rotierendes Surrogat | Wie (a), Wechsel z. B. monatlich | Auskunft nur über mehrere Zuordnungen; Langzeitprofile erschwert | geringer | Option nach dem MVP |
| (d) Kein Akteur, nur Team oder Servicekonto | Stärkste Minimierung | Auskunft entfällt weitgehend | minimal ausser bei Kleinteams | prüfen, falls Pilotkunden dies verlangen; schwächt Incident-Eingrenzung |

Regeln für Option (a): Das Surrogat wird nie aus E-Mail, Name oder OIDC-Subject berechnet (PRV-202). Die Auflösung verlangt einen eigenen Scope, eine Begründung und erzeugt ein `admin_event` (PRV-203). Exporte, Dashboards und API-Antworten enthalten standardmässig kein `actor_ref`; Auswertungen je Person werden nicht angeboten; Teamansichten unterdrücken Gruppen unter einer Mindestgrösse, Vorschlag fünf Personen [A] (PRV-204). Support und Betreiber sehen `actor_ref` nie aufgelöst (PRV-217). Der Entscheid ist ADR-pflichtig und arbeitsrechtlich zu würdigen (JP-08).

### 6.4 Retention-Konzept

Startwerte aus Master v0.2 §05 Retention, «vertraglich abstimmen». Die Spec führt ein einziges Feld `tenants.retention_days` für mehrere Fristen (GAP-A27); dieses Konzept verlangt Fristen je Datenart (PRV-205).

| Datenart | Startwert | Auslöser der Löschung | Mechanismus | Hinweis |
|---|---|---|---|---|
| D1, D2 Rohtext, Treffer, Zuordnung | 0 Tage | Ende des Requests | keine Persistenz; Nachweis über Canary-Tests (T08, T19) | physisches Überschreiben des Arbeitsspeichers wird nicht garantiert (§02 Lifecycle 8) |
| D4, D5 Request- und Admin-Audit | 90 Tage | Fristablauf, Offboarding | Löschlauf der Maintenance-Rolle (DAT-033), ganze Zeitabschnitte (GAP-B25) | je Mandant verlängerbar bis mindestens 365 Tage, falls Art. 4 DSV einschlägig (JP-09) |
| D6 Nutzungsaggregate | 12 Monate | Fristablauf | Löschlauf | – |
| D7 Identität, Mitgliedschaft, Zuordnung `actor_ref` | Dauer der Mitgliedschaft | Austritt, Löschbegehren, Offboarding | Entkopplung (Abschnitt 6.5), `deletion_jobs` | Zugang wird sofort widerrufen (DAT-046) |
| D13 Backups | 30 Tage | Rotation | verschlüsselt; Restore wendet Löschaufträge erneut an (DAT-044) | Löschjournal ausserhalb der wiederherstellbaren Datenbank (GAP-B25) |
| D13 Audit-Export im getrennten Speicher | wie D4 [A] | Fristablauf | eigener Löschlauf | in der Spec nicht geregelt (GAP-PRV-04) |
| D12 Technische Zugriffsprotokolle | Vorschlag 30 Tage [A] | Fristablauf | Rotation | in der Spec nicht geregelt (GAP-PRV-06) |
| Incident-Dokumentation | Vorschlag mindestens 2 Jahre [A] | – | organisatorisch | Art. 15 Abs. 4 DSV [F] verpflichtet den Verantwortlichen; LeLu spiegelt die Frist |
| Rechnungsdaten (B5) | gesetzliche Pflicht | – | ausserhalb des Produkts | Art. 958f OR [F]: zehn Jahre für Geschäftsbücher und Buchungsbelege; Einordnung JP-09 |

Eigene Berechnung: Die grösste Lebensdauer eines Auditeintrags ist Auditfrist plus Backupfrist, mit den Startwerten 90 + 30 = 120 Tage; für Nutzungsaggregate 12 Monate plus 30 Tage. Diese Summe, nicht der Einzelwert, gehört in das Löschkonzept für Kunden (KD-05).

### 6.5 Auskunfts- und Löschprozess über vorhandene Metadaten

Grundsatz (Master v0.2 §09 Kundendokumentation, CMP-023): Der Kunde bleibt als Verantwortlicher auskunftspflichtig (Art. 25 Abs. 4 DSG [F]); der Auftragsbearbeiter unterstützt (Art. 17 Abs. 2 DSV [F]). Nicht gespeicherte Prompts werden nicht rekonstruiert.

```mermaid
sequenceDiagram
  autonumber
  participant BP as Betroffene Person
  participant KV as Kunde als Verantwortlicher
  participant GW as Gateway Control Plane
  participant DB as Metadaten-Datenbank
  BP->>KV: Auskunfts- oder Löschbegehren
  KV->>KV: Identität prüfen, Begehren einordnen
  alt Person ist Nutzende B1 oder B3
    KV->>GW: Auskunftsexport für Identität anfordern
    GW->>DB: Zuordnung actor_ref auflösen, admin_event schreiben
    DB-->>GW: Identität, Mitgliedschaften, Audit-Metadaten
    GW-->>KV: Export maschinenlesbar, ohne Daten anderer Personen
    opt Löschbegehren
      KV->>GW: Löschauftrag Scope identity
      GW->>DB: Zugang widerrufen, Zuordnung löschen, Auftrag ins Löschjournal
      GW-->>KV: Bestätigung mit Datum und Umfang
    end
  else Person kommt nur in Eingaben vor, B2
    KV->>GW: Abfrage nicht möglich, keine Inhalte gespeichert
    GW-->>KV: Standardauskunft zu Bearbeitung, Empfängern und Fristen
    KV->>KV: Eigene Systeme und Anbieter gemäss Route prüfen
  end
  KV-->>BP: Antwort in der Regel innert 30 Tagen
```

| Fall | Was das Gateway liefern oder tun kann | Was nicht |
|---|---|---|
| Auskunft B1, B3 | Gespeicherte Identitätsangaben, Mitgliedschaften und Rollen, Audit-Metadaten zum eigenen `actor_ref` innerhalb der Frist, Aufbewahrungsdauern, Empfänger (aktive Routen mit Anbieter und dokumentierter Region) | Inhalte der Anfragen; Daten nach Ablauf der Frist |
| Auskunft B2 | Standardauskunft: Zweck, dass keine Inhalte gespeichert werden, Empfängerkategorien, Fristen | Suche nach einer Person in früheren Anfragen (weder Texte noch Hashes vorhanden) |
| Löschung B1 | Zugang sofort widerrufen; Zuordnung `actor_ref` → Identität löschen; Auditzeilen bleiben bis Fristablauf bestehen, sind aber im System nicht mehr auflösbar; Löschauftrag überlebt einen Restore | Sofortiges Löschen einzelner Zeilen im Append-only-Audit (GAP-B25); ob Entkopplung genügt: JP-08 |
| Löschung B2 | Nichts zu löschen im Gateway; Hinweis auf Aufbewahrung beim Anbieter gemäss Freigabedossier | Löschung beim Anbieter auslösen (nur über Vertrag und dessen Verfahren, PF-08) |
| Offboarding Mandant | Deletion Job über alle Mandantendaten inkl. Export; Bestätigung (DAT-045, DAT-047) | Vorzeitiges Entfernen aus Backups vor deren Rotation |

### 6.6 Transparenz und Schutz vor Überwachung

- Vor der ersten Nutzung zeigt der Webchat einen Hinweis in verständlicher Sprache: was protokolliert wird (Metadaten) und was nicht (Inhalte), wer die Anfrage erhält, dass ersetzte Angaben keine Anonymität bedeuten und welche Inhalte nicht eingegeben werden dürfen (PRV-213, UX-009, UX-016). Der Kunde kann den Text ergänzen. Die Kenntnisnahme wird nicht als Einwilligung gewertet.
- Art. 26 ArGV 3 [F] untersagt Systeme, die das Verhalten der Arbeitnehmenden am Arbeitsplatz überwachen sollen. Das Produkt bietet deshalb keine Auswertung je Person an (CON-027, CON-028, UX-029; Nicht-Ziel «keine verdeckte Mitarbeitendenüberwachung», §01). Die Auflösung eines Akteurs ist ein begründungspflichtiger Einzelfall.

## 7. Abgeleitete Anforderungen und Tests

Alle Zeilen sind Vorschläge dieses Tracks [A]; Priorität Must, soweit nicht anders vermerkt. Release-Bezeichner wie im Anforderungskatalog.

| ID | Anforderung | Quelle | Test | Release |
|---|---|---|---|---|
| PRV-201 | Audit-, Nutzungs- und Admin-Ereignisse dürfen nur Felder eines versionierten Feldkatalogs enthalten; jedes neue Feld braucht eine dokumentierte Datenschutzbewertung. | §04 Audit | T-PRV-01 | R0.3 |
| PRV-202 | `actor_ref` muss ein Zufallswert je Mitgliedschaft bzw. Servicekonto sein und darf nicht aus Identitätsmerkmalen berechnet werden; die Zuordnung liegt getrennt. | §04 Audit; GAP-A19 | T-PRV-02 | R0.1 |
| PRV-203 | Die Auflösung `actor_ref` → Identität muss einen eigenen Scope und eine Begründung verlangen und ein `admin_event` erzeugen. | §04 Audit, §01 Nicht-Ziele | T-PRV-03 | R0.3 |
| PRV-204 | Exporte, Dashboards und Listen dürfen standardmässig kein `actor_ref` enthalten; Teamansichten müssen Gruppen unter der Mindestgrösse unterdrücken. | §07 Admin Screens | T-PRV-04, T-PRV-12 | R0.4 |
| PRV-205 | Aufbewahrungsfristen müssen je Datenart getrennt konfigurierbar sein, mit Plattformgrenzen; Voreinstellung sind die Startwerte aus §05. | §05 Retention; GAP-A27 | T-PRV-05 | R0.5 |
| PRV-206 | Der Löschlauf muss Datenbank, Audit-Export und Löschjournal umfassen und einen inhaltsfreien Nachweis (Zeitraum, Anzahl) erzeugen. | §05 Retention | T-PRV-05 | R0.5 |
| PRV-207 | Das System muss einen Auskunftsexport je Identität liefern, der ausschliesslich Daten dieser Identität enthält und protokolliert wird. | §09 Kundendokumentation | T-PRV-06 | R0.5 |
| PRV-208 | Ein Löschauftrag mit Scope `identity` muss den Zugang widerrufen, die Zuordnung löschen und nach einem Restore erneut wirken. | §05 Retention, §09 | T-PRV-07 | R0.5 |
| PRV-209 | Die Kundendokumentation muss eine Standardauskunft für Personen enthalten, die nur in Eingaben vorkommen. | §09 Kundendokumentation | Review | R1.0 |
| PRV-210 | Eine Providerroute darf nur aktivierbar sein, wenn alle Pflichtpunkte der Freigabe erfüllt, `approved_at` und der Freigebende gesetzt und die Freigabe nicht abgelaufen ist; eine Änderung von `region_claim`, Endpunkt oder Vertragspartei setzt die Freigabe zurück. | §09 Providerfreigabe; §05 `provider_configs` | T-PRV-08, T07 | R0.3 |
| PRV-211 | Jede Freigabe muss ein Überprüfungsdatum tragen; vor Ablauf wird gewarnt, das Verhalten bei Ablauf ist ein Auftraggeberentscheid (Abschnitt 14, Punkt 5). | §09 Providerfreigabe | T-PRV-09 | R0.5 |
| PRV-212 | Die UI muss je Route Vertragspartei, Anbieter, dokumentierte Region als Angabe des Anbieters, dokumentierte Aufbewahrung und Freigabedatum anzeigen. | §07 Model Routes, §08 Varianten | Review, E2E | R0.4 |
| PRV-213 | Der Webchat muss vor der ersten Eingabe den Transparenzhinweis anzeigen; er muss später abrufbar sein. | §07 User Journey 1–2 | E2E | R0.4 |
| PRV-214 | SECRET, HIGH_RISK und CH_ID müssen auf externen Routen Teil des Plattform-Minimums sein und dürfen im MVP von keinem Mandanten gelockert werden. | §03 Datenklassen, Policy-Format; GAP-A07 | T09 | R0.2 |
| PRV-215 | Das System muss für ein Zeitfenster, einen Mandanten und eine Route einen inhaltsfreien Incident-Extrakt erzeugen (Anzahl Requests, Kategoriensummen, Anzahl Akteure, Empfänger). | §04 Incident Response | T-PRV-10 | R0.5 |
| PRV-216 | Vorfälle müssen in einem Register ohne Inhalte dokumentiert und mindestens zwei Jahre aufbewahrt werden. | §04 Incident Response; Art. 15 Abs. 4 DSV | Review | R1.0 |
| PRV-217 | Support- und Betreiberrollen dürfen `actor_ref` nicht auflösen können. | §04 Rollen | T-PRV-03 | R0.3 |
| PRV-218 | Mandantenübergreifende Auswertungen dürfen nur aggregierte Betriebskennzahlen umfassen; Rückmeldungen zu Fehlentscheiden werden ohne Inhalt erfasst. | §09 TOM, §05 | Review | R0.5 |
| PRV-219 | Auskunftsexport und Löschauftrag müssen als Selbstbedienung für den Tenant owner verfügbar sein, damit die Frist von in der Regel 30 Tagen nicht vom Betreiber abhängt. (Should) | §09; Art. 25 Abs. 7 DSG | Demonstration | R0.5 |
| PRV-220 | Das System muss je Mandant einen Bearbeitungssteckbrief exportieren: Datenkategorien, Empfänger je aktiver Route mit Staat, Fristen, Verweis auf TOM. (Should) | §09 Rechtsrahmen (Art. 12 DSG) | Review | R0.5 |

| Test | Inhalt | Abnahme |
|---|---|---|
| T-PRV-01 | Schreibversuch eines nicht katalogisierten Felds in Audit- und Admin-Ereignisse; Canary in `safe_metadata` | Abgelehnt; kein Canary persistiert |
| T-PRV-02 | `actor_ref` zweier synthetischer Identitäten; Vergleich mit Identitäts-ID, Subject und deren Digests | Kein Zusammenhang ableitbar; App-Rolle ohne Scope kann die Zuordnung nicht lesen |
| T-PRV-03 | Auflösung ohne Scope, ohne Begründung, als Support, als Betreiber | 403; mit Scope und Begründung entsteht ein `admin_event` |
| T-PRV-04 | CSV- und API-Export des Audits | Kein `actor_ref` ohne ausdrückliche, protokollierte Anforderung |
| T-PRV-05 | Fristablauf je Datenart mit künstlich gealterten Zeilen, inkl. Export-Speicher; Mandant B bleibt unberührt | Abgelaufene Zeilen entfernt; Nachweis vorhanden |
| T-PRV-06 | Auskunftsexport für eine synthetische Identität mit Mitgliedschaft in zwei Mandanten | Nur eigene Daten des anfragenden Mandanten; vollständig; protokolliert |
| T-PRV-07 | Löschauftrag `identity`, danach Restore aus älterem Backup | Zuordnung nach Restore wieder gelöscht; Zugang bleibt widerrufen |
| T-PRV-08 | Aktivierung einer Route mit unvollständiger Freigabe; Änderung von `region_claim` an aktiver Route | Aktivierung scheitert; Route wird bis zur neuen Freigabe nicht mehr bedient |
| T-PRV-09 | Abgelaufenes Überprüfungsdatum | Verhalten gemäss Entscheid (Warnung oder Sperre), reproduzierbar |
| T-PRV-10 | Incident-Extrakt nach synthetischem Verkehr mit Canary-Werten | Extrakt enthält nur Zahlen und Kennungen, keinen Canary |
| T-PRV-11 | Automatische Textprüfung von UI-Texten und Dokumentation gegen die Liste unzulässiger Aussagen (5.5) | Kein Treffer ausserhalb gekennzeichneter Negativbeispiele |
| T-PRV-12 | Teamansicht mit Gruppe unter der Mindestgrösse | Werte unterdrückt |

## 8. Provider-Freigabeprozess

Grundlage: Master v0.2 §09 «Vor Providerfreigabe dokumentieren», §02 Lifecycle 6, §05 `provider_configs`, §07 Model Routes; CMP-019 bis CMP-021. Die Spec modelliert nur `region_claim`, `approved_at` und `status`; die vorgeschlagenen Zusatzfelder gehen als Antrag an Track data (GAP-PRV-02). Empfehlung wie in GAP-A23: zweistufig, der Betreiber gibt die Providerkonfiguration frei, der Mandant aktiviert die Route.

```mermaid
stateDiagram-v2
  [*] --> Entwurf
  Entwurf --> InPruefung: Dossier eingereicht
  InPruefung --> Entwurf: Nachweis fehlt
  InPruefung --> Freigegeben: Privacy und Security geben frei, approved_at gesetzt
  Freigegeben --> Aktiv: Mandant aktiviert Route
  Aktiv --> Freigegeben: Mandant deaktiviert Route
  Aktiv --> Gesperrt: Vorfall oder Änderung von Region, Endpunkt, Vertrag
  Freigegeben --> Gesperrt: Überprüfung fällig und nicht erneuert
  Gesperrt --> InPruefung: Neue Prüfung
  Gesperrt --> [*]: Route stillgelegt
```

Ohne Zustand «Aktiv» wird keine Anfrage an den Anbieter gesendet (fail closed). Checkliste je Providerkonfiguration:

| ID | Prüfpunkt | Nachweis | Bezug Datenmodell |
|---|---|---|---|
| PF-01 | Vertragspartei und Rolle: Vertrag durch LeLu (K1) oder BYOK (K2); Weisungskette | Vertragsreferenz, bei BYOK Bestätigung des Kunden | Vorschlag `contract_party` |
| PF-02 | Auftragsbearbeitungsbedingungen des Anbieters liegen vor (Version, Datum) | Dokumentverweis | Vorschlag `evidence_ref` |
| PF-03 | Unterauftragsbearbeiter des Anbieters und dessen Änderungsmechanismus | Liste mit Abrufdatum | Vorschlag `evidence_ref`; fliesst in KD-03 |
| PF-04 | Tatsächliche Verarbeitungsregion für genau diese Konfiguration (Endpunkt, Deployment), nicht aus dem Modellnamen abgeleitet | Vertrag oder Konfigurationsnachweis (CMP-020) | `region_claim` |
| PF-05 | Support- und Zugriffsregionen: von wo aus können Mitarbeitende des Anbieters zugreifen | Angabe des Anbieters | Vorschlag `access_regions` |
| PF-06 | Aufbewahrung von Eingaben und Antworten, Missbrauchs- und Sicherheitslogs; «Zero Retention» nur, wenn für diese Konfiguration nachgewiesen | Vertrag oder Konfigurationsnachweis | Vorschlag `retention_claim` |
| PF-07 | Training und Feedback: Nutzung der Daten für Modelltraining vertraglich und in der Konfiguration ausgeschlossen | Vertrag, Einstellung | Vorschlag `training_excluded` |
| PF-08 | Löschbarkeit: auf Verlangen und bei Vertragsende; Verfahren und Frist | Vertrag | `evidence_ref` |
| PF-09 | Sicherheit des Anbieters und dessen Meldepflicht bei Vorfällen (Kanal, Frist) | Angaben des Anbieters, Vertrag | `evidence_ref` |
| PF-10 | Auslandtransfer: Staat in Anhang 1 DSV, anerkannte Standarddatenschutzklauseln mit Schweizer Anpassungen oder Zertifizierung des konkreten US-Unternehmens unter dem Swiss-U.S. Data Privacy Framework (Anhang 1 DSV, in Kraft seit 15.09.2024 [F]); ergänzende Massnahmen | Juristische Beurteilung (JP-04) | Vorschlag `transfer_mechanism` |
| PF-11 | Bearbeitet der Anbieter Daten zu eigenen Zwecken (z. B. Missbrauchserkennung)? Einordnung als Auftragsbearbeiter oder eigener Verantwortlicher | Juristische Beurteilung (JP-01) | `evidence_ref` |
| PF-12 | Technische Konfiguration: Endpunkt aus dem Betreiberkatalog, fester Host und Port, keine Redirects, Eintrag in der Egress-Allowlist | Konfigurationsreview (Track sec) | `endpoint_ref`, `adapter_type`, `secret_ref` |
| PF-13 | Zulässige Datenklassen je Route | Entscheid Privacy Owner | `model_routes.data_class_limit` |
| PF-14 | Verbindungstest mit fest hinterlegtem synthetischem Text bestanden | Testprotokoll (UX-038) | – |
| PF-15 | Freigabe durch Privacy Owner und Security Engineer, bei BYOK zusätzlich Tenant owner; Überprüfungsdatum | Freigabevermerk | `approved_at`, `status`; Vorschlag `approved_by`, `review_due_at` |
| PF-16 | Kundendokumente nachgeführt (KD-03, KD-04); bei allgemeiner Genehmigung Kunden vorab informiert (Art. 7 Abs. 2 DSV [F]) | Versandnachweis | – |

Erneute Prüfung wird ausgelöst durch: Änderung von Region, Endpunkt, Modell, Vertrag oder Unterauftragsbearbeitern, Vorfall beim Anbieter, Wegfall einer Transfergrundlage, Ablauf des Überprüfungsdatums (Vorschlag zwölf Monate [A]). Für die lokale Route (K4) entfallen PF-05, PF-10 und PF-11; PF-06 bis PF-08 gelten für den eigenen Betrieb (keine Inhaltsprotokolle, §08 Local AI Deployment). Dieses Dokument trifft keine Aussage über konkrete Anbieter; jede Angabe im Dossier braucht einen datierten Nachweis.

## 9. Kundendokumente und TOM-Katalog

### 9.1 Kundendokumente

Alle Dokumente haben den Status «Vorlage zu erstellen». Rollen gemäss Team Charter; «Juristische Stelle» ist extern zu beauftragen (CMP-002). KD-06 steht in Master v0.2 §09 und ist deshalb ergänzt.

| ID | Dokument | Kerninhalt | Zuständig (Entwurf) | Juristische Prüfung | Status |
|---|---|---|---|---|---|
| KD-01 | Auftragsbearbeitungsvertrag | Gegenstand, Weisungen, Unterauftragsbearbeiter, Unterstützungspflichten, Meldung, Rückgabe und Löschung; Variante mit Mindestinhalten nach Art. 28 Abs. 3 DSGVO | Privacy Engineer, Owner LeLu KLG | zwingend | Vorlage zu erstellen |
| KD-02 | TOM-Anhang | Abschnitt 9.2 in Kundenfassung | Security Engineer, Privacy Engineer | ja | Vorlage zu erstellen |
| KD-03 | Unterauftragsbearbeiterliste | Je Eintrag Zweck, Staat, Zugriffsländer, Bereiche Support, Logs, Backups, Modellanbieter (CMP-012) | DevOps/Platform Engineer, Privacy Engineer | ja | Vorlage zu erstellen |
| KD-04 | Datenflussdiagramm | Abschnitt 3.4 je Deployment-Variante und Route | Software-Architekt, Privacy Engineer | nein | Vorlage zu erstellen |
| KD-05 | Lösch- und Retentionkonzept | Abschnitt 6.4 inkl. Summenfristen und Restore-Regel | Datenbank-Architekt, Privacy Engineer | ja | Vorlage zu erstellen |
| KD-06 | Datenschutzhinweise (Textbausteine für den Kunden) | Angaben nach Art. 19 DSG, Empfänger und Staaten je Route | Privacy Engineer, Tech Writer | zwingend | Vorlage zu erstellen |
| KD-07 | Acceptable Use | Zulässige Anwendungsfälle, ausgeschlossene Inhalte (Hochrisikodaten, Geheimnisse), keine Entscheidungsautomaten, Grenzen des Produkts | Requirements Engineer, Privacy Engineer | ja | Vorlage zu erstellen |
| KD-08 | Incident-Kontakte | Rollen, Kanal, Erreichbarkeit beider Seiten, Vertretung; nur Rollen im Repo | Security Engineer, Owner LeLu KLG | nein | Vorlage zu erstellen |
| KD-09 | Supportzugriff | Voraussetzungen, Genehmigung, Dauer, Protokollierung, sichtbare Daten (SEC-067) | Security Engineer, DevOps/Platform Engineer | ja | Vorlage zu erstellen |
| KD-10 | Export und Offboarding | Metadatenexport, Deletion Job, Fristen, Bestätigung, Backups | Datenbank-Architekt, Tech Writer | ja | Vorlage zu erstellen |

### 9.2 TOM-Katalog

Gliederung nach den Schutzzielen und Kontrollen von Art. 2 und 3 DSV [F] und der Liste in Master v0.2 §09 TOM (CMP-015). Status aller Massnahmen: geplant, nicht implementiert. «Nachweis» nennt den vorgesehenen Wirksamkeitstest (CMP-016).

| ID | Kontrolle (Art. 3 DSV) | Massnahme | Anforderungen | Nachweis |
|---|---|---|---|---|
| TOM-01 | Datenminimierung (Art. 6, 7 DSG) | Kein Rohtextspeicher; Audit nur Allowlist; keine inhaltsabgeleiteten Kennungen | SEC-007, SEC-008, SEC-083, SEC-084, PRV-201 | T08, T-PRV-01 |
| TOM-02 | Datenminimierung | Sperre, Entfernen, Ersetzen vor Egress; zweite Prüfung; Prüfung der Antwort | PRV-002 bis PRV-009, PRV-041, PRV-093 | T01, T04 |
| TOM-03 | Zugriffskontrolle | Rollen und Scopes, keine Wildcard-Rolle, Vier-Augen-Prinzip für Lockerungen | SEC-061 bis SEC-068, PRV-080 | T06, T09 |
| TOM-04 | Zugriffskontrolle | Mandantentrennung serverseitig, PostgreSQL RLS, zusammengesetzte Fremdschlüssel | DAT-022 bis DAT-031 | T05 |
| TOM-05 | Zugriffskontrolle | Pseudonymer Akteur, Auflösung nur protokolliert | PRV-202 bis PRV-204, PRV-217 | T-PRV-02, T-PRV-03 |
| TOM-06 | Zugangskontrolle | Rechenzentrum und physischer Schutz über den Hosting-Anbieter | OPS-001, OPS-063 | Vertrags- und Standortnachweis |
| TOM-07 | Benutzerkontrolle | OIDC mit PKCE, MFA für Admins, API-Keys mit Ablauf und Widerruf, keine eigene Passwortauthentisierung | SEC-044, SEC-074, SEC-076, DAT-046 | T06 |
| TOM-08 | Datenträger- und Speicherkontrolle | Verschlüsselte Backups, Schlüssel im KMS, Swap und Core Dumps aus | SEC-025, SEC-077, SEC-078 | T12 |
| TOM-09 | Speicherkontrolle | Audit über Schreibrolle ohne UPDATE und DELETE; Integritätsprüfung; Export in getrennten Speicher | DAT-032, SEC-049, SEC-050 | Security-Fixture, T12 |
| TOM-10 | Transportkontrolle | TLS 1.2 oder höher, intern mTLS oder Netzwerkisolation | SEC-080, SEC-081 | Security-Fixture |
| TOM-11 | Bekanntgabekontrolle | Feste Providerendpunkte, Egress nur für freigegebene Ziele, kein Regionswechsel, Inferenz ohne Egress | SEC-020, PRV-013, PRV-018, OPS-013 | T07, T15, T19 |
| TOM-12 | Bekanntgabekontrolle | Providerfreigabe mit Dossier; Route ohne Freigabe inaktiv | CMP-019 bis CMP-021, PRV-210, PRV-211 | T-PRV-08 |
| TOM-13 | Eingabekontrolle, Nachvollziehbarkeit | Audit-Start vor Egress, Abschluss vor Antwort; Policy-Versionen unveränderlich; Audit-Zugriffe protokolliert | SEC-085 bis SEC-090, PRV-078 | T09, T14 |
| TOM-14 | Wiederherstellung | Backups, Restore-Test, RPO höchstens 24 h, RTO höchstens 4 h; Löschungen nach Restore erneut angewendet | NFR-005, NFR-006, OPS-049, DAT-044 | T12 |
| TOM-15 | Verfügbarkeit, Zuverlässigkeit | Limits, Quoten, Timeouts; fail closed statt fail open; Alarme | PRV-048, SEC-086 bis SEC-088 | T03, T11, T16 |
| TOM-16 | Systemsicherheit | Gepinnte Abhängigkeiten, SBOM, Scans, signierte Images, gehärtete Container | SEC-055, OPS-032, OPS-043 | CI-Berichte |
| TOM-17 | Erkennung und Beseitigung | Canary-Überwachung, Alarm bei unerwartetem Egress und Auditfehlern, Runbooks, Abschaltmechanismen | SEC-034, SEC-092, OPS-058 | T08, T19, Übung |
| TOM-18 | Speicherbegrenzung | Fristen je Datenart, Löschlauf, Deletion Job, Löschjournal | DAT-039 bis DAT-047, PRV-205 bis PRV-208 | T-PRV-05, T-PRV-07 |
| TOM-19 | Organisatorisch | Supportzugriff befristet, vom Kunden genehmigt, ohne Rohtexte | SEC-067, PRV-217 | T-PRV-03 |
| TOM-20 | Organisatorisch | Sichere Entwicklung: nur synthetische Daten, keine Produktionskopien in Testumgebungen, Review-Pflicht | CON-011, OPS-011, QA-001 | Review |
| TOM-21 | Organisatorisch | Incident-Prozess mit Meldung an den Kunden, Register, Übung | CMP-004, SEC-091 bis SEC-095, PRV-215, PRV-216 | Übungsprotokoll |
| TOM-22 | Organisatorisch | Zweckbindung: keine Nutzung für Training oder Produktverbesserung; kein Personenranking | CMP-017, CMP-018, CON-028, PRV-218 | Review |

## 10. Technischer Incident- und Meldeprozess

Der technische Ablauf (Erkennen, Eindämmen, Sichern, Wiederanlauf) steht im Threat Model Abschnitt 12. Hier geht es um Pflichten, Inhalte und die Grenzen der verfügbaren Daten.

### 10.1 Pflichten und Fristen

| Wer | Pflicht | Frist | Quelle |
|---|---|---|---|
| LeLu als Auftragsbearbeiter | Meldung jeder Verletzung der Datensicherheit an den Kunden, unabhängig von der Risikohöhe | so rasch als möglich | Art. 24 Abs. 3 DSG [F]; EDÖB-Breach Ziff. 1.2 |
| Kunde als Verantwortlicher | Meldung an den EDÖB bei voraussichtlich hohem Risiko; Information der Betroffenen, wenn zu deren Schutz erforderlich oder vom EDÖB verlangt; Dokumentation, mindestens zwei Jahre | so rasch als möglich | Art. 24 Abs. 1 und 4 DSG [F]; Art. 15 DSV [F] |
| Bei anwendbarer DSGVO: Verantwortlicher | Meldung an die Aufsichtsbehörde, ausser bei voraussichtlich fehlendem Risiko | unverzüglich und möglichst binnen 72 Stunden ab Kenntnis | Art. 33 Abs. 1 DSGVO [EU] |
| Bei anwendbarer DSGVO: Auftragsverarbeiter | Meldung an den Verantwortlichen | unverzüglich | Art. 33 Abs. 2 DSGVO [EU] |

Zielwerte als Vorschlag [A], vertraglich und juristisch zu bestätigen (JP-10): Erstmeldung an den Kunden innert 24 Stunden nach Feststellung, Incident-Extrakt innert 48 Stunden, Abschlussbericht nach Behebung. Die Zielwerte sollen dem Kunden genügend Zeit für eine allfällige 72-Stunden-Meldung lassen; sie ersetzen «so rasch als möglich» nicht.

```mermaid
sequenceDiagram
  autonumber
  participant BT as Betrieb LeLu
  participant PO as Privacy Owner LeLu
  participant KV as Kunde als Verantwortlicher
  participant AB as Aufsichtsbehörde
  BT->>BT: Erkennen und eindämmen gemäss Threat Model 12
  BT->>PO: Feststellung mit Zeitpunkt, Route, Mandanten
  PO->>PO: Einordnen: Verletzung der Datensicherheit oder sonstiger Datenschutzvorfall
  PO->>KV: Erstmeldung über Incident-Kontakt
  BT->>PO: Incident-Extrakt ohne Inhalte
  PO->>KV: Folgemeldung mit Extrakt, Empfängern, Massnahmen
  KV->>KV: Risiko beurteilen, eigenes Wissen über Inhalte ergänzen
  opt Meldepflicht bejaht
    KV->>AB: Meldung, fehlende Angaben nachliefern
  end
  PO->>KV: Abschlussbericht, Freigabe des Wiederanlaufs dokumentiert
```

### 10.2 Verfügbare und bewusst nicht verfügbare Angaben

Zuordnung zu den Angaben, die Art. 15 Abs. 1 DSV [F] für die Meldung des Verantwortlichen verlangt:

| Angabe (Art. 15 Abs. 1 DSV) | Quelle im Gateway | Grenze |
|---|---|---|
| a. Art der Verletzung | Einordnung im Runbook, Szenario gemäss 10.3 | – |
| b. Zeitpunkt und Dauer | Audit-Zeitstempel, Deploy- und Konfigurationshistorie, Alarme, Netzwerk-Flussprotokolle | Bei Auditverlust bis zum RPO unvollständig (GAP-B27) |
| c. Kategorien und ungefähre Anzahl der Personendaten | Summen der Kategorienzählung je Zeitfenster und Route; Anzahl Requests; Tokens | Zählt nur **erkannte** Kategorien; bei einer Erkennungslücke ist gerade das Unerkannte nicht gezählt |
| d. Kategorien und ungefähre Anzahl der betroffenen Personen | Anzahl unterschiedlicher `actor_ref` (Nutzende) | Zahl der in Eingaben genannten Dritten ist nicht bestimmbar; die PERSON-Zählung ist nur eine Obergrenze mit Mehrfachzählung |
| e. Folgen und Risiken | Empfänger je Route: Anbieter, dokumentierte Region, dokumentierte Aufbewahrung | Bewertung liegt beim Kunden; Inhalte kennt nur er |
| f. Getroffene und vorgesehene Massnahmen | Runbook-Protokoll, Abschaltungen, Schlüsselrotation | – |
| g. Ansprechperson | Incident-Kontakte KD-08 | – |

Bewusst **nicht** verfügbar und auch im Vorfall nicht zu erheben (Master v0.2 §04 Incident Response: «Keine Rohtexte für Forensik nachträglich sammeln»): Eingaben, Antworten, Treffertexte, Prompt-Hashes (kein Abgleich «war Text X betroffen»), Speicherabbilder der Gateway- oder Inferenzprozesse, Header und IP-Adressen im Audit, Identität Dritter. Folge: Der Umfang wird als **Obergrenze** aus Metadaten gemeldet; die Meldung weist diese Grenze ausdrücklich aus (GAP-B30).

### 10.3 Szenarien und Einordnung

Die Einordnung als «Verletzung der Datensicherheit» im Sinn von Art. 5 lit. h DSG [F] ist je Szenario juristisch zu bestätigen (JP-10). Vorschlag [A]: Der Kunde wird in allen Fällen informiert.

| Szenario | Vorläufige Einordnung [A] | Besonderheit |
|---|---|---|
| Rohtext in Logs, Traces oder Datenbank gefunden | Verletzung, sobald Unbefugte Zugang hatten; in jedem Fall Verstoss gegen die Leitplanke | Betroffene Segmente isolieren und löschen; Umfang über Zeitfenster |
| Mandantenübergreifender Zugriff auf Metadaten | Verletzung (Offenlegung an Unbefugte) | Betroffene Mandanten beidseitig informieren |
| Erkennungslücke: Personendaten unverändert an freigegebenen Anbieter gesendet | Offen: Empfänger war autorisiert; möglicherweise keine Sicherheitsverletzung, aber Abweichung von Policy und Vertrag | Route oder Kategorie einschränken; Löschung beim Anbieter gemäss PF-08 anfragen |
| Vorfall beim Modellanbieter | Verletzung in der Kette; Anbieter meldet an LeLu (K1) oder an den Kunden (K2) | Meldeweg je Konstellation in KD-08 festhalten |
| Schlüssel kompromittiert (Gateway- oder Providerschlüssel) | Sicherheitsvorfall; Verletzung, falls damit Daten abgeflossen sind | Nutzung seit vermutetem Abfluss aus dem Audit |
| Verlust oder Manipulation von Auditdaten | Verletzung (Integrität, Verfügbarkeit) | Integritätsprüfung, Restore |
| Kompromittierter Host mit Zugriff auf den Arbeitsspeicher | Verletzung; schlimmster Fall, alle im Zeitfenster bearbeiteten Rohtexte gelten als potenziell offengelegt | Nur Obergrenze bestimmbar (§02 Trust Boundaries) |

### 10.4 Mindestinhalt der Meldung an den Kunden

Vorfall-ID; Zeitpunkt der Feststellung; Art und Szenario; betroffene Mandanten-ID, Routen und Zeitfenster; Incident-Extrakt (PRV-215); Empfänger mit dokumentierter Region und Aufbewahrung; ergriffene und geplante Massnahmen; ausdrücklicher Hinweis, welche Angaben das Gateway nicht liefern kann; Ansprechrolle und Kanal; Zeitpunkt der nächsten Information. Keine Inhalte, keine Namen von Nutzenden.

## 11. Zwingend juristisch zu prüfende Punkte (LEG-01)

| ID | Prüfpunkt | Auslöser im Design |
|---|---|---|
| JP-01 | Rollenqualifikation je Konstellation K1 bis K4, insbesondere BYOK, On-Prem mit Supportzugriff, Modellanbieter mit eigenen Zwecken, Betriebslogs von LeLu | 3.2, PF-01, PF-11 |
| JP-02 | Auftragsbearbeitungsvertrag: Anforderungen nach Art. 9 DSG und Mindestinhalte nach Art. 28 Abs. 3 DSGVO; ein Vertrag für beide Regime | KD-01 |
| JP-03 | Unterauftragsbearbeiter: spezifische oder allgemeine Genehmigung (Art. 7 DSV), Ankündigungsfrist, Folgen eines Widerspruchs; Aktivierung einer Route als Genehmigung | 8, KD-03 |
| JP-04 | Auslandbekanntgabe je Anbieter und Route: Anhang 1 DSV, Standarddatenschutzklauseln, Zertifizierungsstatus unter dem Swiss-U.S. Data Privacy Framework, Fernzugriff als Bekanntgabe, Behördenzugriff, ergänzende Massnahmen | PF-04, PF-05, PF-10 |
| JP-05 | Berufs- und Amtsgeheimnis sowie Sektorregeln (Art. 321 StGB, Art. 62 DSG, Art. 9 Abs. 1 lit. b DSG); kantonales Recht für kantonale und kommunale Stellen; öffentliches Beschaffungs- und Auslagerungsrecht | CMP-009, Pilotauswahl |
| JP-06 | Flüchtige Bearbeitung besonders schützenswerter Daten bis zur Sperre in SaaS; Verhältnis zu Art. 30 Abs. 2 lit. c DSG; genügen Acceptable Use und Vertrag | RISK-PRV-05 |
| JP-07 | Einordnung des transformierten Texts beim Anbieter (Personendaten oder nicht) nach Schweizer Recht; Übertragbarkeit von C-413/23 P (ergangen zur Verordnung 2018/1725) auf die DSGVO; Folgen von Rn. 111 für die Informationspflicht des Kunden | 5.1 |
| JP-08 | Akteur-Pseudonym: Umfang der Auskunft über Audit-Metadaten, Entkopplung als Löschung, Zulässigkeit der Auflösung; Arbeitsrecht (Art. 26 ArGV 3, Art. 328b OR), Mitwirkungsrechte | 6.3, 6.5 |
| JP-09 | Aufbewahrung: Angemessenheit von 90 Tagen, 12 Monaten und 30 Tagen; Art. 4 DSV (mindestens ein Jahr) im Einzelfall; Legal Hold; Rechnungsdaten nach Art. 958f OR; Incident-Dokumentation | 6.4 |
| JP-10 | Vorfälle: Einordnung der Szenarien (insbesondere Erkennungslücke), vertragliche Meldefrist und Inhalt, Haftung, Zusammenspiel mit Art. 33 DSGVO | 10 |
| JP-11 | Verzeichnis der Bearbeitungstätigkeiten: Pflicht oder Ausnahme für LeLu (Art. 12 DSG, Art. 24 DSV), Inhalt als Auftragsbearbeiter; Art. 30 DSGVO | 4 |
| JP-12 | DSFA: Pflicht und Zeitpunkt beim Kunden; eigene Beurteilung von LeLu für den Plattformbetrieb; rechtlicher Status und Haftung der Vorlage | DSFA-Screening-Vorlage |
| JP-13 | Anwendbarkeit der DSGVO auf LeLu und auf Kunden (Art. 3), Vertreter in der Union (Art. 27) | 4.1 |
| JP-14 | EU AI Act: ob und in welcher Rolle Gateway und lokales Klassifikationsmodell erfasst sind; Beobachtung der Schweizer KI-Regulierung | §09 Rechtsrahmen; CMP-008 |
| JP-15 | Informationspflicht gegenüber Nutzenden und Dritten (Art. 19–20 DSG): Wortlaut der Datenschutzhinweise und des Webchat-Hinweises | KD-06, PRV-213 |
| JP-16 | Aussagen in Produkt, Dokumentation und Vertrieb: lauterkeits- und vertragsrechtliche Prüfung der Sprachregelung | 5.5 |
| JP-17 | Gewährleistung und Haftung für die Erkennungsleistung; Durchsetzung des Acceptable Use | 5.3, KD-07 |
| JP-18 | Aktuelle Hinweise des EDÖB zu KI und Auslandbekanntgabe unmittelbar vor dem Pilot erneut prüfen | CMP-026 |
| JP-19 | Vorführung des Demos mit dem Anbieterschlüssel eines Interessenten: Nutzung von dessen Anbieterkonto, Kosten, Haftung bei versehentlicher Eingabe echter Daten; Hinweistext vor der Vorführung. Geringe Dringlichkeit, solange nur synthetische Daten verwendet werden | 13 |

## 12. Lücken und Widersprüche der Spezifikation (Datenschutz)

| ID | Schwere | Befund | Spec-Stellen | Vorschlag |
|---|---|---|---|---|
| GAP-PRV-01 | hoch | Die Leitplanke «kein persistenter Prompt-Speicher» gilt nur für das Gateway. Aufbewahrung beim Modellanbieter ist nur als Dokumentationspunkt erwähnt; es fehlt eine Anforderung, sie den Nutzenden und Admins je Route anzuzeigen | Leitplanken; §09 Providerfreigabe; §07 Model Routes | PRV-212; Sprachregelung 5.5 |
| GAP-PRV-02 | hoch | `provider_configs` kennt `region_claim` und `approved_at`, aber weder Freigebende, Überprüfungsdatum, Vertragspartei, Transfermechanismus, Aufbewahrungsangabe noch Nachweisverweis; Ergänzung zu GAP-A23 | §05; §09 | Zusatzfelder gemäss Abschnitt 8 an Track data |
| GAP-PRV-03 | mittel | Rolle von LeLu bei Variante B (On-Prem) und bei Supportzugriff ist nicht festgelegt | §08 Varianten; §09 Rollen | K3 in 3.2; JP-01 |
| GAP-PRV-04 | mittel | Auditfrist 90 Tage ohne Regel für den getrennten Audit-Export; mögliche Kollision mit Art. 4 Abs. 5 DSV (mindestens ein Jahr), falls beim Kunden einschlägig; Incident-Dokumentation ohne Frist | §04 Audit Tampering; §05 Retention | PRV-205, PRV-206, PRV-216; JP-09 |
| GAP-PRV-05 | hoch | «Unterstützung für Auskunft/Löschung über vorhandene Metadaten» ist mit Append-only-Audit und undefiniertem Pseudonym nicht umsetzbar beschrieben; `deletion_jobs.scope` kennt keinen Personenbezug; Ergänzung zu GAP-A19, GAP-B25, GAP-B26 | §04; §05; §09 | 6.3, 6.5; PRV-202, PRV-207, PRV-208 |
| GAP-PRV-06 | mittel | IP-Adressen und technische Zugriffsprotokolle am Ingress und in der WAF sind weder als Personendaten eingeordnet noch befristet | §02 Lifecycle 1; §08 Baseline | Frist und Zweck festlegen (6.4) |
| GAP-PRV-07 | hoch | Was im Produktkontext als meldepflichtige Verletzung gilt, ist offen, insbesondere die Erkennungslücke gegenüber einem freigegebenen Anbieter; keine Zielwerte für die Meldung an den Kunden (vgl. Bemerkungen zu CMP-004, CMP-007) | §04 Incident Response; §09 Rechtsrahmen | 10.1, 10.3; JP-10 |
| GAP-PRV-08 | mittel | Kategorienzählung je Akteur kann selbst sensible Rückschlüsse erlauben (HIGH_RISK-Sperre je Person); die Spec behandelt Audit-Metadaten als unkritisch | §04 Audit; §09 Rollen | 6.2, 6.3; RISK-PRV-04 |
| GAP-PRV-09 | mittel | Mandantenspezifische Regeln und Wörterbücher können Personendaten oder Geheimnisse enthalten und stehen dauerhaft in unveränderlichen Policy-Versionen; Löschung ist nicht vorgesehen (vgl. Bemerkung zu DAT-005) | §03 Detektion; §05 `policies` | Muster statt Listen; Löschkonzept für Policy-Inhalte in ADR |
| GAP-PRV-10 | niedrig | Die Liste der zu dokumentierenden Subprozessoren nennt Support, Logs, Backups und Modellanbieter, nicht aber Hosting-Anbieter und Identity Provider | §09 Rollen und Datenflüsse | KD-03 um beide ergänzen |
| GAP-PRV-11 | mittel | Die Informationspflicht ist als Artikel genannt, aber es fehlt die Aussage, wie in Eingaben genannte Dritte berücksichtigt werden und wer dies trägt | §09 Rechtsrahmen, Kundendokumentation | KD-06, PRV-209; JP-15 |
| GAP-PRV-12 | niedrig | «DSGVO nur soweit anwendbar» ohne Merkmal je Mandant, das Dokumentvariante und Meldetexte steuert | §09 Rechtsrahmen | Mandantenmerkmal gemäss 4.1 |
| GAP-PRV-13 | hoch | Der Demo-Schnitt D1 lässt echte Anbieter ohne Providerfreigabe zu; §09 verlangt «Bei fehlender Prüfung Route deaktiviert lassen». Vertretbar nur mit ausschliesslich synthetischen Daten und einem ausdrücklichen, nicht produktiv nutzbaren Demo-Modus | §09 Providerfreigabe; §10 Release Gates; Vorgabe Demo-Schnitt D1 | PRV-222, PRV-223; ADR «Demo-Modus» |
| GAP-PRV-14 | mittel | Im Demo-Schnitt D1 gibt es weder Retention-Jobs noch Löschaufträge; die Startwerte aus §05 sind nicht umgesetzt. Ohne Zurücksetzen bleiben Protokolldaten unbefristet in der SQLite-Datei | §05 Retention; Vorgabe Demo-Schnitt D1 | PRV-226 |
| GAP-PRV-15 | mittel | Die Namensheuristik ohne lokales Modell ist in §03 nicht vorgesehen (§03 verlangt das lokale Modell für kontextuelle Entitäten); ihr Recall ist unbekannt. Gefahr, dass das Publikum die Demo-Erkennung für die Produktleistung hält | §03 Verarbeitungsstrategie; §10 Erkennungsbenchmark | PRV-221; keine Leistungszahlen im Demo nennen |

## 13. Demo-Schnitt D1: Datenschutzvorgaben

Grundlage ist die Vorgabe des Auftraggebers zum Demo-Schnitt D1 (Abschnitt 2): ein Prozess, SQLite, Demo-Anbieter ohne Netzwerk als Standard, echte Anbieter (OpenAI, Anthropic, Google Gemini) nur mit dem Schlüssel des Kunden und nur mit synthetischen Daten, kein produktiver Betrieb. Das Demo ist kein Pilot. Es ersetzt keine Freigabe aus den Abschnitten 8 bis 11 und keines der Release Gates aus Master v0.2 §10.

### 13.1 Einordnung

- Solange ausschliesslich synthetische Daten eingegeben werden, entstehen als Personendaten nur Anmelde-, Sitzungs- und Verbindungsdaten der vorführenden Person sowie Protokoll-Metadaten zu ihrem Akteur [A]. Die Rollen K1 bis K4 werden nicht wirksam. Mit einem echten Anbieter liegt technisch die BYOK-Konstellation K2 vor: Schlüssel und Anbieterkonto gehören dem Kunden.
- Das Hauptrisiko ist organisatorisch (RISK-PRV-14): Bei einer Vorführung werden spontan echte Angaben eingetippt. Die Erkennung ist im Demo schwächer als im Zielbild (GAP-PRV-15).
- Was ein echter Anbieter mit den empfangenen Texten macht (Aufbewahrung, Missbrauchsprüfung), richtet sich nach dem Konto und den Bedingungen des Kunden und ist im Demo nicht geprüft. Die Oberfläche macht dazu keine Angaben ausser «nicht geprüft».

### 13.2 Datenfluss im Demo

```mermaid
flowchart LR
  subgraph HOST["Vorführrechner oder Demo-Host"]
    B["Browser: Oberfläche, Verlauf nur im Arbeitsspeicher"]
    subgraph PROC["Ein Prozess: FastAPI-Gateway"]
      P["Regeln, Policy, Transformation, Egress-Check, Antwortprüfung"]
      SIM["Demo-Anbieter, lokale Simulation"]
    end
    DB[("SQLite: Konfiguration, Protokoll nur Metadaten")]
    OL["Ollama, optional, nur lokal"]
  end
  subgraph EXT["Extern, nur nach bewusster Aktivierung"]
    PR["Echter Anbieter mit Schlüssel des Kunden"]
  end
  B -->|"synthetischer Rohtext"| P
  P <-->|"Klassifizierung, optional"| OL
  P -->|"Standard: transformierter Text"| SIM
  P ==>|"nur bei aktiver Demo-Route: transformierter Text"| PR
  P -->|"Metadaten"| DB
  P -->|"geprüfte Antwort"| B
```

Den Vorführrechner verlässt Inhalt nur über den fett gezeichneten Pfeil, also nur bei aktivierter echter Route und nur nach erfolgreicher Policy-Prüfung und Egress-Check.

### 13.3 Vorgaben für den Demo-Schnitt D1

Aus dem MVP-Katalog gelten bereits im Demo: PRV-201 (Feldkatalog, vereinfacht), PRV-202, PRV-213, PRV-214, T-PRV-11 sowie der Default-Katalog 6.1, soweit die Funktion im Demo vorhanden ist. Nicht im Demo: PRV-203 bis PRV-212 und PRV-215 bis PRV-220, weil sie OIDC, mehrere Mandanten, Retention-Jobs oder Providerdossiers voraussetzen. Zusätzlich gelten:

| ID | Vorgabe | Test |
|---|---|---|
| PRV-221 | Jede Seite zeigt dauerhaft «Demo» und «Erkennung nicht lückenlos»; die Seite Ausprobieren zusätzlich «Nur erfundene Beispieldaten eingeben». Ist kein lokales Modell aktiv, ist die Namenserkennung als «einfache Heuristik» gekennzeichnet. | T-PRV-13 |
| PRV-222 | Standard ist der Demo-Anbieter ohne Netzwerk. Eine echte Anbieterroute ist nach Start und nach dem Zurücksetzen inaktiv; nur der Demo-Administrator schaltet sie ein, mit der Bestätigung «nur synthetische Daten». Die Aktivierung erzeugt ein Admin-Ereignis. | T-PRV-14 |
| PRV-223 | Bei aktiver echter Route zeigt Ausprobieren einen gut sichtbaren Hinweis mit dem Anbieternamen und dem Satz, dass der transformierte Text das Gerät verlässt. Status der Route: «Demo, nicht freigegeben» (`approved_at` leer). Region und Aufbewahrung werden als «nicht geprüft» angezeigt. | T-PRV-15 |
| PRV-224 | SQLite-Protokoll, Server-Logs und Fehlerantworten enthalten keine Rohtexte, Treffertexte, Platzhalterzuordnung, Prompt-Hashes, IP-Adressen oder User-Agent; das Zugriffsprotokoll enthält weder Body noch Querystring. | T-PRV-16 |
| PRV-225 | Der Akteur im Protokoll ist für den Demo-Administrator und je API-Schlüssel ein Zufallswert, nicht der Benutzername oder Schlüsselpräfix (Demo-Variante von PRV-202). | T-PRV-02 |
| PRV-226 | Ein Befehl setzt das Demo zurück: Protokoll- und Nutzungszeilen gelöscht, API-Schlüssel widerrufen, Anbieterschlüssel gelöscht, echte Routen inaktiv. Von der Demo-Datenbank werden keine Backups angelegt. | T-PRV-17 |
| PRV-227 | Der Anbieterschlüssel des Kunden wird nur geschrieben, nie angezeigt, nie geloggt und nie protokolliert. Die Speicherform legt Track sec fest. | T-PRV-16 |
| PRV-228 | Oberfläche, README und Demo-Anleitung bestehen die automatische Prüfung gegen die Sprachregelung 5.5 (T-PRV-11 als CI-Schritt). | T-PRV-11 |
| PRV-229 | Die Oberfläche bietet synthetische Beispieltexte für alle Datenklassen an (E-Mail-Domains nur reservierte Testdomains, Prüfziffern gültig, aber erfunden), damit niemand eigene Texte braucht. | Review |

| Test | Inhalt | Abnahme |
|---|---|---|
| T-PRV-13 | Alle Seiten in hell und dunkel, mit und ohne lokales Modell | Kennzeichnungen nach PRV-221 sichtbar und per Tastatur erreichbar |
| T-PRV-14 | Start, Zurücksetzen, Aktivierung ohne Bestätigung, Aktivierung durch Nicht-Administrator | Nach Start und Zurücksetzen nur Demo-Anbieter; Aktivierung ohne Bestätigung abgelehnt; Admin-Ereignis vorhanden |
| T-PRV-15 | Anfrage bei aktiver echter Route gegen einen Fake-Endpunkt | Hinweis sichtbar; Status «Demo, nicht freigegeben»; keine geprüft wirkenden Regionsangaben |
| T-PRV-16 | Synthetische Canary-Werte (Name, E-Mail, Fake-Schlüssel im offensichtlich unechten Format) in Eingabe, Fehlerfall und Anbieterkonfiguration; danach Suche in SQLite-Datei, Logausgabe und Fehlerantworten | Kein Canary gefunden |
| T-PRV-17 | Zurücksetzen nach synthetischem Verkehr | Keine Protokoll- und Nutzungszeilen, keine Schlüssel, nur Demo-Anbieter aktiv |

### 13.4 Vorführcheckliste

1. Vor der Vorführung zurücksetzen (PRV-226); prüfen, dass nur der Demo-Anbieter aktiv ist.
2. Für echte Anbieter einen eigenen, begrenzten Schlüssel des Kunden verwenden, der nach der Vorführung beim Anbieter widerrufen wird [A].
3. Bei aktiver echter Route nur die vorbereiteten Beispieltexte verwenden; freie Eingaben des Publikums nur mit dem Demo-Anbieter.
4. Grenzen offen sagen: Demo, Erkennung nicht lückenlos, Platzhalter sind keine Anonymisierung, keine Providerfreigabe, kein Benchmark.
5. Nach der Vorführung echte Route ausschalten und zurücksetzen.

### 13.5 Was das Demo nicht belegt

Erkennungsqualität (kein Benchmark), Providerfreigabe, Mandantentrennung mit RLS, Aufbewahrung und Löschung, Auskunft, Incident-Prozess, Betrieb. Ein Einsatz mit echten Personendaten, auch bei Interessenten mit deren Daten, ist ausgeschlossen, bis die Release Gates aus Master v0.2 §10 erfüllt sind.

## 14. Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Akteur-Pseudonym im Audit | (a) Zufallswert je Mitgliedschaft mit getrennter Zuordnung; (b) schlüsselabhängiger Digest; (c) rotierend; (d) kein Akteur | (a), vorbehältlich JP-08; (c) als spätere Option |
| 2 | Zulässige Regionen für externe Routen im Pilot | (a) nur Schweiz; (b) Schweiz und Staaten gemäss Anhang 1 DSV ohne USA; (c) zusätzlich zertifizierte US-Anbieter; (d) jede Region mit Garantien | (b) für den Pilot; (c) erst nach JP-04 |
| 3 | BYOK im Pilot | (a) nicht anbieten; (b) anbieten mit gleichem Freigabedossier und Bestätigung des Kunden als Vertragspartei | (b), sofern JP-01 die Rollen bestätigt; sonst (a) |
| 4 | Zielwerte für die Vorfallmeldung an Kunden | (a) nur «so rasch als möglich»; (b) zusätzlich Zielwerte 24 h und 48 h | (b); setzt Bereitschaft und Vertretung voraus (vgl. RISK-INF-04) |
| 5 | Verhalten bei abgelaufener Providerfreigabe | (a) Warnung, Route bleibt aktiv; (b) Route wird gesperrt | (b) mit Vorwarnung 30 Tage; Verfügbarkeitsfolge bewusst in Kauf nehmen |
| 6 | Aufbewahrungsfristen und deren Grenzen | Startwerte aus §05 bestätigen oder anpassen; Obergrenze für Mandanten | Startwerte bestätigen; Audit je Mandant 30 bis 365 Tage [A]; JP-09 |
| 7 | Plattform-Minimum im MVP | (a) HIGH_RISK, CH_ID, SECRET nie lockerbar; (b) mit Vier-Augen-Freigabe lockerbar | (a) |
| 8 | Deployment für Kunden mit Geheimnispflichten | (a) im Pilot ausschliessen; (b) nur On-Prem mit lokaler Route; (c) SaaS nach Einzelprüfung | (a) für den Pilot, (b) als Ausbaupfad |
| 9 | Juristische Stelle und Budget für LEG-01 | Auswahl und Zeitpunkt | Beauftragung vor Abschluss der Konzeptionsphase, weil JP-01, JP-04 und JP-08 das Datenmodell beeinflussen |
| 10 | Verzeichnis der Bearbeitungstätigkeiten bei LeLu | (a) nur falls Pflicht; (b) in jedem Fall führen | (b) |
| 11 | Echte Anbieter im Demo-Schnitt D1 | (a) nur Demo-Anbieter; (b) echte Anbieter mit Kundenschlüssel unter PRV-222 und PRV-223 | (b), mit eigenem, begrenztem Schlüssel des Kunden, der danach widerrufen wird |
| 12 | Freie Eingaben des Publikums bei der Vorführung | (a) nur vorbereitete Beispieltexte; (b) freie Eingaben | (a) bei aktiver echter Route; (b) nur mit dem Demo-Anbieter |
| 13 | Lebensdauer der Demo-Daten | (a) Zurücksetzen nach jeder Vorführung; (b) Daten bleiben bis zum nächsten Release | (a) |

Nicht geklärt in diesem Track: die Einordnung konkreter Modellanbieter (kein Anbieter wurde geprüft), die Wirksamkeit der Erkennung (Benchmark steht aus), der Stand der EDPB-Leitlinien zur Pseudonymisierung, die amtliche Fassung von C-413/23 P (geprüft wurde eine Kopie des Urteilstexts), die Vorgaben einzelner Kantone und Branchen.

## 15. Auswirkungen auf das Backlog

| Ticket (Vorschlag) | Inhalt | Bezug | Abhängigkeit | Release |
|---|---|---|---|---|
| LEG-01 (Spec, erweitert) | Juristische Prüfung der Punkte JP-01 bis JP-18; Ergebnis als datierter Prüfvermerk | Abschnitt 11 | DISC-01 | vor R1.0, JP-01, JP-04, JP-08 vor R0.1 |
| LEG-02 (Teil B, präzisiert) | Kundendokumente KD-01 bis KD-10 als technische Entwürfe | Abschnitt 9.1 | LEG-01 | R0.5 |
| DS-01 | Akteur-Pseudonym: Zuordnung, Auflösungs-Scope, Protokollierung, ADR | PRV-202, PRV-203, PRV-217 | IAM-01, DB-01 | R0.1 |
| DS-02 | Feldkatalog für Audit-, Admin- und Nutzungsereignisse mit Datenschutzbewertung | PRV-201 | AUD-01 | R0.3 |
| DS-03 | Aufbewahrung je Datenart, Löschlauf inkl. Export, Löschjournal | PRV-205, PRV-206 | AUD-01, OPS-01 | R0.5 |
| DS-04 | Auskunftsexport und Löschauftrag je Identität | PRV-207, PRV-208, PRV-219 | DS-01, DS-03 | R0.5 |
| DS-05 | Providerfreigabe: Zustandsmodell, Zusatzfelder, Aktivierungssperre, Anzeige je Route | PRV-210 bis PRV-212, PF-01 bis PF-16 | ROUTE-01, LEG-01 | R0.3 |
| DS-06 | Transparenzhinweis im Webchat, Sprachregelung, automatische Textprüfung | PRV-213, T-PRV-11 | UI-01 | R0.4 |
| DS-07 | Incident-Extrakt, Meldevorlage, Vorfallregister, Übung | PRV-215, PRV-216 | AUD-01, OPS-01 | R0.5 |
| DS-08 | Exporte ohne Akteur, Mindestgruppengrösse, Bearbeitungssteckbrief | PRV-204, PRV-220 | UI-01, COST-01 | R0.4 |
| DS-09 | DSFA-Screening mit jedem Pilotkunden durchführen und ablegen | DSFA-Screening-Vorlage | LEG-01 | R1.0 |
| DS-10 | Tests T-PRV-01 bis T-PRV-17 in den Testkatalog aufnehmen | Abschnitte 7, 13.3 | QA-01 | laufend |
| DS-11 | Demo-Kennzeichnung, Transparenzhinweis, Hinweis bei aktiver echter Route, Aktivierung mit Bestätigung | PRV-213, PRV-221 bis PRV-223; T-PRV-13 bis T-PRV-15 | UI-01, ROUTE-01 (Demo-Umfang) | Demo-Schnitt D1 |
| DS-12 | Canary-Test über SQLite, Logs und Fehlerantworten; zufälliger Akteur; Anbieterschlüssel nur schreibbar | PRV-224, PRV-225, PRV-227; T-PRV-16 | AUD-01, ROUTE-01 (Demo-Umfang) | Demo-Schnitt D1 |
| DS-13 | Befehl zum Zurücksetzen, synthetische Beispieltexte, Sprachprüfung in CI, Vorführcheckliste in der Demo-Anleitung | PRV-226, PRV-228, PRV-229; T-PRV-11, T-PRV-17 | SEC-01, UI-01 | Demo-Schnitt D1 |

Weitere Folgen: PRIV-01 und POL-01 übernehmen PRV-214 (Plattform-Minimum). AUD-01 muss vor dem Schema-Freeze den Entscheid 1 kennen, weil Audit-Tabellen später schwer zu ändern sind. ROUTE-01 darf keinen echten Anbieter für Personendaten anbinden, bevor DS-05 und die Prüfpunkte PF-01 bis PF-16 erfüllt sind; die einzige Ausnahme ist der Demo-Modus des Demo-Schnitts D1 mit ausschliesslich synthetischen Daten unter PRV-222 und PRV-223 (GAP-PRV-13, ADR «Demo-Modus»). Für den Demo-Schnitt D1 sind DS-11 bis DS-13 Pflicht. Das Release Gate «Datenschutz-/Providerfreigabe» (Master v0.2 §10) erhält damit prüfbare Kriterien: Prüfvermerk LEG-01, freigegebene Dossiers je Route, KD-01 bis KD-10 geprüft, DSFA-Screening je Pilotkunde, T-PRV-01 bis T-PRV-12 bestanden.
