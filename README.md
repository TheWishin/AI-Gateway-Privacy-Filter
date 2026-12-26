# Gateway AI

**LeLu Gateway AI** ist ein B2B-Gateway, das KI-Anfragen vor dem Versand an freigegebene Modelle **lokal prüft**, vertrauliche Inhalte nach Regeln **minimiert, sperrt oder pseudonymisiert** und die Entscheidungen **nachvollziehbar** macht. Initialer Zielmarkt sind Schweizer KMU.

> **Status: erste Beta `0.1.0-beta.1` zum Testen mit erfundenen Daten (Stand 22.12.2026).** Phasentor 1 mit Auflagen bestanden. Echte Daten erst nach der Datenschutz- und Security-Freigabe.
> Dieses Repository enthält Vorab-Software und Konzeptdokumente. Es ist keine geprüfte oder zertifizierte Lösung. Es wird weder vollständige Erkennung vertraulicher Inhalte noch automatische Rechtskonformität zugesichert. Pseudonymisierte Daten können personenbezogen bleiben.

## Was Gateway AI ist — und was nicht

| Ist | Ist nicht |
|---|---|
| Eine kontrollierte Schnittstelle (Text-API und Webchat) zu freigegebenen Modellrouten | Ein eigenes Sprachmodell |
| Lokale Erkennung durch deterministische Regeln plus lokales Klassifizierungsmodell | Eine allgemeine DLP-Suite oder ein Internet-Proxy |
| Deterministische Policy-Entscheidung: sperren, schwärzen, pseudonymisieren, erlauben | Ein Werkzeug zur Überwachung von Mitarbeitenden |
| Nachvollziehbarkeit über Metadaten-Audit ohne Rohtexte | Ein Speicher für Prompts oder Antworten |

Grundsätze: *deny by default*, *fail closed*, kein persistenter Prompt-/Antwortspeicher, keine Rohtexte in Logs, serverseitige Mandantentrennung. Das lokale Modell klassifiziert nur — entschieden und transformiert wird deterministisch.

## Stand und Vorgehen

1. **Konzeption** (abgeschlossen für D1): Anforderungen, Gap-Analyse, Architekturvalidierung, lokale KI, Sicherheit, Infrastruktur, Backlog → `docs/`
2. **Demo-Release D1** (vorführbereit seit 15.12.2026): Tickets in `docs/backlog/release-d1-demo.md`, umgesetzt in kleinen Pull Requests mit unabhängigem Review und CI als Merge-Gate. Ablauf der Vorführung: `docs/runbooks/demo-d1-drehbuch.md`. Bekannte Grenzen stehen dort und in den Pull Requests.
3. **Fundament R0** (in Arbeit seit 16.12.2026): Lieferkettenprüfungen in der CI, interne Sicherheitsprüfung mit den Befunden im Bedrohungsmodell (`docs/security/threat-model.md`, Abschnitt 18), Register der D1-Abkürzungen in ADR-023. Das Gate G-R0 ist nicht erreicht: Die ADRs 002, 004 und 008 sowie E3 von ADR-007 sind nicht entschieden, und `main` hat keinen Branch-Schutz. Stand im Release-Plan: `docs/backlog/release-plan.md`, Abschnitt 5.2.

## Beta testen

Die Beta `0.1.0-beta.1` gibt es als fertiges Paket für macOS, Windows und Linux: herunterladen, [uv](https://docs.astral.sh/uv/getting-started/installation/) installieren und mit einem Skript starten. Node.js, Python und OpenSSL sind nicht nötig. Die Beta prüft ohne das lokale Modell; was sie deshalb nicht erkennt, steht in der Anleitung unter «Bekannte Grenzen». Nur mit erfundenen Daten testen, nicht für den produktiven Einsatz.

- Download: [Releases](https://github.com/TheWishin/AI-Gateway-Privacy-Filter/releases) (Vorabversion `v0.1.0-beta.1`)
- Anleitung: [`docs/beta/testanleitung.md`](docs/beta/testanleitung.md)
- Änderungen: [`CHANGELOG.md`](CHANGELOG.md)

## Demo D1 starten

Voraussetzungen: [uv](https://docs.astral.sh/uv/) und Node.js 22. Nur erfundene Testdaten verwenden.

```bash
./scripts/demo.sh
```

Das Skript erzeugt beim ersten Start ein Demo-Passwort in `var/demo.env`, baut die Oberfläche und startet das Gateway auf `http://127.0.0.1:8080`. Ohne Admin-Passwort und Pepper bricht der Start mit einer klaren Meldung ab.

| Variable | Bedeutung | Standard |
|---|---|---|
| `GATEWAY_ADMIN_PASSWORD` | Passwort des Demo-Administrators (12 bis 256 Zeichen, sonst startet das Gateway nicht) | Pflicht |
| `GATEWAY_KEY_PEPPER` | Geheimer Pepper für API-Schlüssel-Digests (mindestens 32 Zeichen) | Pflicht |
| `GATEWAY_ALLOW_REAL_PROVIDERS` | Echte KI-Anbieter freischalten | `false` |
| `GATEWAY_OPENAI_API_KEY`, `GATEWAY_OPENAI_MODEL` | Schlüssel und Modell-ID für OpenAI | leer |
| `GATEWAY_ANTHROPIC_API_KEY`, `GATEWAY_ANTHROPIC_MODEL` | Schlüssel und Modell-ID für Anthropic | leer |
| `GATEWAY_CLASSIFIER` | `heuristic` oder `ollama` (lokales Modell, siehe ADR-003) | `heuristic` |

Alternativ mit Docker: `GATEWAY_ADMIN_PASSWORD=... GATEWAY_KEY_PEPPER=... docker compose up --build`.

## Entwicklung

```bash
uv sync --locked
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run lint-imports && uv run pytest
cd apps/web && npm ci && npm run typecheck && npm test && npm run build
```

Das Lieferketten-Gate der CI (Secret-Scan, Abhängigkeitsprüfung, SBOM mit Lizenzprüfung, SAST) und seine lokalen Befehle beschreibt [`docs/infrastructure/lieferketten-gate.md`](docs/infrastructure/lieferketten-gate.md).

Aufbau nach ADR-014: `apps/gateway` (Dienst), `packages/privacy` (reiner Kern `gw_privacy`), `packages/inference` (lokales Modell), `packages/contracts` (OpenAPI und TypeScript-Typen), `apps/web` (Oberfläche), `tools/fake_provider` (Testanbieter).

Die Dokumentation ist auf Deutsch (Schweizer Rechtschreibung), Code und Commits sind auf Englisch.

## Testdaten

In diesem Repository werden **ausschliesslich synthetische Daten** verwendet. Namen, Adressen, Kennnummern und Schlüssel in Beispielen und Tests sind künstlich erzeugt; Ähnlichkeiten mit realen Personen oder Organisationen sind zufällig.

## Lizenz

© 2026 LeLu KLG. Alle Rechte vorbehalten. Der Lizenzentscheid ist ausstehend; bis dahin wird keine Nutzungslizenz erteilt. Einzige Ausnahme: Die veröffentlichte Beta `0.1.0-beta.1` dürfen Sie herunterladen und auf Ihren eigenen Rechnern mit erfundenen Daten testen; weitere Rechte erteilt sie nicht.
