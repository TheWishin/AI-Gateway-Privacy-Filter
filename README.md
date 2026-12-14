# Gateway AI

**LeLu Gateway AI** ist ein B2B-Gateway, das KI-Anfragen vor dem Versand an freigegebene Modelle **lokal prüft**, vertrauliche Inhalte nach Regeln **minimiert, sperrt oder pseudonymisiert** und die Entscheidungen **nachvollziehbar** macht. Initialer Zielmarkt sind Schweizer KMU.

> **Status: Konzeptionsphase (Stand 14.12.2026).**
> Dieses Repository enthält Vorab-Software und Konzeptdokumente. Es ist keine implementierte, geprüfte oder zertifizierte Lösung. Es wird weder vollständige Erkennung vertraulicher Inhalte noch automatische Rechtskonformität zugesichert. Pseudonymisierte Daten können personenbezogen bleiben.

## Was Gateway AI ist — und was nicht

| Ist | Ist nicht |
|---|---|
| Eine kontrollierte Schnittstelle (Text-API und Webchat) zu freigegebenen Modellrouten | Ein eigenes Sprachmodell |
| Lokale Erkennung durch deterministische Regeln plus lokales Klassifizierungsmodell | Eine allgemeine DLP-Suite oder ein Internet-Proxy |
| Deterministische Policy-Entscheidung: sperren, schwärzen, pseudonymisieren, erlauben | Ein Werkzeug zur Überwachung von Mitarbeitenden |
| Nachvollziehbarkeit über Metadaten-Audit ohne Rohtexte | Ein Speicher für Prompts oder Antworten |

Grundsätze: *deny by default*, *fail closed*, kein persistenter Prompt-/Antwortspeicher, keine Rohtexte in Logs, serverseitige Mandantentrennung. Das lokale Modell klassifiziert nur — entschieden und transformiert wird deterministisch.

## Stand und Vorgehen

1. **Konzeption** (laufend): Anforderungen, Gap-Analyse, Architekturvalidierung, lokale KI, Sicherheit, Infrastruktur, Backlog → `docs/`
2. **Implementierung** erst nach abgeschlossener Konzeption, in kleinen, überprüfbaren Pull Requests mit unabhängigem Review und CI als Merge-Gate.

Die Dokumentation ist auf Deutsch (Schweizer Rechtschreibung), Code und Commits sind auf Englisch.

## Testdaten

In diesem Repository werden **ausschliesslich synthetische Daten** verwendet. Namen, Adressen, Kennnummern und Schlüssel in Beispielen und Tests sind künstlich erzeugt; Ähnlichkeiten mit realen Personen oder Organisationen sind zufällig.

## Lizenz

© 2026 LeLu KLG. Alle Rechte vorbehalten. Der Lizenzentscheid ist ausstehend; bis dahin wird keine Nutzungslizenz erteilt.
