# ADR-024: Wie geht Gateway AI mit den offiziellen Desktop- und Mobile-Apps der KI-Hersteller um?

Version 0.1 (Entwurf) · 15.12.2026 · Team Gateway AI — Solution-Architekt · Bezug: Master-Spezifikation v0.2

## Status

| Feld | Wert |
|---|---|
| Status | Vorgeschlagen (Entscheid des Owners offen) |
| Datum des Entscheids | offen |
| Ticket | D1-14 (Browser-Erweiterung als Hilfsmittel) |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-017 (Antwortfilter und Platzhalter), ADR-018 (Mehranbieter-Routing) |

Die Nummer ADR-024 ist für diesen Entscheid reserviert.

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | Solution-Architekt |
| Beteiligte Fachrollen | Security Engineer, Privacy Engineer, Rechtsperson (externe Prüfung) |
| Annahme durch | Owner LeLu KLG |

## Kontext

Die offiziellen Desktop- und Mobile-Apps von ChatGPT und Claude sprechen direkt mit den Herstellern. Dieser Verkehr passiert Gateway AI nicht und wird dort nicht geprüft. Das Produkt kann diese Nutzung weder erkennen noch verhindern. Die Frage ist, welche Massnahmen im MVP vertretbar sind und was offen kommuniziert wird. Die ausführliche Analyse steht in `docs/konzeption/desktop-apps-durchsetzung.md`.

Randbedingungen: Gateway AI ist ausdrücklich kein Werkzeug zur Überwachung von Mitarbeitenden (README). Die Sicherheitsinvarianten verbieten Rohtexte in Logs und Audit und persistente Inhalte. Das Recht (nDSG, Art. 328b OR, ArGV 3 Art. 26, bei EU-Kunden DSGVO und Mitbestimmung) setzt enge Grenzen und verlangt Rechtsprüfung. Alle Angaben zu Herstellerfunktionen sind zu verifizieren. **Annahme:** Viele Zielkunden (Schweizer KMU) haben keine zentrale Geräteverwaltung.

## Entscheidungstreiber

1. Sicherheitsinvarianten und kein neuer zentraler Angriffspunkt.
2. Rechtmässigkeit und Verhältnismässigkeit, keine Verhaltensüberwachung.
3. Ehrliche Aussage über die Grenzen des Produkts.
4. Aufwand und Betriebsrisiko im MVP.
5. Wirkung auf die Lücke.

## Optionen

### Option A: TLS-abfangender Forward-Proxy mit Firmen-Root-CA

Verkehr zu den Herstellern wird entschlüsselt und durch die Prüfung geleitet. Fragil wegen Certificate Pinning, undokumentierten und wechselnden App-Protokollen, Streaming und WebSockets. Der Abfangpunkt ist selbst ein hohes Sicherheitsrisiko und ein erheblicher Eingriff in die Privatsphäre.

### Option B: Enterprise-Kontrollen der Hersteller als Ergänzung

SSO, Domain-Verifizierung, Aufbewahrungs- und Admin-Einstellungen, Audit-Schnittstellen. Konkrete Funktionen sind zu verifizieren. Wirkt nicht auf den Inhalt vor dem Versand.

### Option C: Desktop-Apps per MDM oder Netzwerkrichtlinie einschränken, eigenen Chat und Browser-Erweiterung anbieten

Kleiner Eingriff, nur auf verwalteten Geräten wirksam. Die Browser-Erweiterung (D1-14) ist ein Hilfsmittel, keine Durchsetzung.

### Option D: Endpunkt-DLP-Agenten Dritter

Ausserhalb des Umfangs von Gateway AI. Kunden können sie selbst einsetzen.

### Option E: In D1 nichts tun, Grenze klar kommunizieren

Keine Massnahme, nur ehrliche Aussage in Demo und Unterlagen.

## Trade-offs

| Kriterium | A TLS-Proxy | B Herstellerkontrollen | C Sperren und Ersatz | E Nichts, kommunizieren |
|---|---|---|---|---|
| Sicherheit und Invarianten | schwach: zentraler Abfangpunkt | unberührt | unberührt | unberührt |
| Datenschutz | sehr hoher Eingriff | gering | gering bis mittel | keiner |
| Aufwand und Komplexität | hoch | niedrig | niedrig bis mittel | niedrig |
| Betrieb (SaaS und On-Prem) | eigener Dienst, hohes Ausfallrisiko | Kundensache | MDM des Kunden nötig | keiner |
| Umkehrbarkeit | schwer (CA-Verteilung) | leicht | leicht | leicht |
| Wirkung auf die Lücke | theoretisch hoch, praktisch ungewiss | indirekt | mittel, nur verwaltete Geräte | keine |

Option D bleibt ausserhalb der Bewertung, weil sie nicht Teil des Produkts ist.

## Entscheid

Empfehlung (kein Entscheid, solange der Owner nicht angenommen hat): Kein TLS-Abfangen im MVP. Umsetzung von Option C zusammen mit Option B, dazu die Browser-Erweiterung D1-14 als Hilfsmittel für die Weboberflächen der Hersteller. In D1 gilt Option E: die Grenze wird in Demo und Dokumentation genannt. Option A bleibt als spätere, eigens freigegebene Option offen, nur mit Rechtsprüfung, Bedrohungsmodell und Pilot.

Begründung: Option A verletzt den Grundsatz, keinen zentralen Punkt zu schaffen, der Inhalte aller Geräte lesen kann, und ist wegen Pinning und wechselnder Protokolle unsicher in der Wirkung. Die Optionen B und C erreichen einen Teil der Wirkung mit kleinem Eingriff und sind schnell umsetzbar.

## Validierung

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| Rechtsprüfung der Optionen B und C für Pilotkunden | schriftliche Rückmeldung einer Rechtsperson | Rechtsperson, Privacy Engineer | offen | offen |
| Prüfung der Herstellerkontrollen | Liste mit Quellen und Abrufdatum | Solution-Architekt | offen | offen |
| Browser-Erweiterung als Hilfsmittel | Abnahme D1-14, Security-Review | Security Engineer | D1-14 | offen |
| Aussage zur Grenze in Demo und Kundenunterlagen | Wortlaut enthält «keine Durchsetzung» | Produktverantwortliche | D1-13 | offen |

Neubeurteilung auslösen würde: ein Pilotkunde mit Geräteverwaltung und Mitarbeitendenvertretung, der Option A verlangt; belegte Pinning-Freiheit der Apps; ein dokumentierter, stabiler Weg der Hersteller für Prüfdienste (zu verifizieren).

## Konsequenzen

**Positiv:** Keine neue Angriffsfläche, kleiner Eingriff, Rechtsrisiko tief, ehrliche Aussage.

**Negativ und Restrisiken:** Die Lücke bleibt für private Geräte, Mobile Apps und nicht verwaltete Geräte offen. Die Erweiterung ist umgehbar. Kunden könnten sie als Kontrolle missverstehen.

**Folgearbeiten:** Ticket D1-14 (nach der Demo oder bei freier Zeit), Aussagen in Kundenunterlagen, Prüfung der Herstellerkontrollen, Rechtsprüfung vor dem Pilot.

**Auswirkungen auf Sicherheit und Datenschutz:** In diesem ADR selbst keine neuen Datenflüsse. Die Erweiterung sendet Text nur an das konfigurierte Gateway (Details in D1-14), ohne Speicherung.

## Quellen

1. `docs/konzeption/desktop-apps-durchsetzung.md` (Konzept dieses Entwurfs).
2. Aussagen zu Herstellerfunktionen: UNVERIFIZIERT (Modellwissen), zu verifizieren.
3. Rechtsnormen nach Titel genannt, von einer Rechtsperson zu prüfen.

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Kein TLS-Abfangen im MVP | A oder nicht A | nicht A |
| 2 | Umfang der Massnahmen im MVP | B, C, E | B plus C, in D1 E |
| 3 | D1-14 bauen | in D1, nach D1, nicht | nach D1 |
| 4 | Rechtsprüfung vor dem Pilot | ja, nein | ja |

## Auswirkungen auf das Backlog

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| D1-14 | Browser-Erweiterung als Hilfsmittel | D1-08, D1-09 | Abnahmekriterien in `docs/backlog/d1-14-browser-erweiterung.md` erfüllt |
