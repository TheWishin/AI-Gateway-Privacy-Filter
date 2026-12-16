# Lieferketten-Gate in der CI (SEC-01)

Version 0.1 · 16.12.2026 · Team Gateway AI — DevOps/Platform Engineer · Bezug: Release-Plan R0, Ticket SEC-01; Infrastrukturplanung 8.1 (Stufe S4); CI-Stufen [`ci-pipeline-stufen-und-pflichtpruefungen.md`](../design/platform/supply-chain/ci-pipeline-stufen-und-pflichtpruefungen.md) (S4a bis S4e); [Tech-Stack](../architecture/tech-stack-und-lizenzen.md) §4.7, §6, §8.5; Engineering-Handbuch 9.3, 10.1, 14.3, 14.4, 15.4

## 1. Zweck

SEC-01 verlangt Secret-Scan, Abhängigkeitsprüfung (SCA), SBOM, Lizenzprüfung und SAST als Merge-Gate. Abnahme laut Release-Plan: Ein bewusst eingebautes Test-Finding (Fake-Secret, Lizenzverstoss) blockiert den Merge. Umgesetzt ist das als vier Jobs im Workflow `ci` (`.github/workflows/ci.yml`). Jeder Job wird bei einem Befund rot. Jeder Job enthält einen Selbsttest, der einen eingebauten Befund erzeugt und verlangt, dass die Prüfung ihn meldet; damit ist die Abnahme bei jedem Lauf nachgewiesen und nicht nur einmalig.

Die übrigen Teile der Stufe S4 (IaC- und Compose-Policy S4f) sowie Image-SBOM, Signatur und Provenance (S6) sind nicht Teil dieses Schritts (Abschnitt 10).

## 2. Übersicht

| Job (Name des Checks) | Stufe | Werkzeug und Version | Blockiert bei | Selbsttest | Artefakt |
|---|---|---|---|---|---|
| `secret-scan` («secret scan (gitleaks)») | S4b | gitleaks 8.30.1, Release-Binary, SHA-256 geprüft | jedem Fund in der Historie (alle Commits ab `HEAD`) oder im Arbeitsbaum | Fake-Token und Fake-Gateway-Schlüssel, zur Laufzeit erzeugt; Commit mit späterer Löschung | – |
| `dependency-audit` («dependency audit (pip-audit, npm audit)») | S4a | pip-audit 2.10.1 mit OSV; npm audit (npm aus Node 22) | Python: jedem bekannten Eintrag; npm: Schweregrad hoch und kritisch; `MAL-` immer | PyYAML 5.3 und minimist 1.2.5 müssen blockieren | – |
| `sbom-licenses` («SBOM and licence check») | S4d, S4e | cyclonedx-bom 9.0.1 (`cyclonedx-py`), `npm sbom`; eigenes Prüfskript | leerer oder fehlender SBOM; Lizenz nicht auf der Erlaubnisliste, verboten, unbekannt oder fehlend | `planted-copyleft-fixture` (GPL-3.0-only) und `planted-unlicensed-fixture` müssen scheitern | `sbom`: vier CycloneDX-JSON, 90 Tage |
| `sast` («SAST (ruff security rules, web rules)») | S4c | ruff 0.17.6, Regelgruppe `S`; eigene Web-Regeln mit TypeScript 5.9.3 | jedem Befund | Positiv- und Negativbeispiele je Regel in den Unit-Tests | – |

Alle Versionen sind fest: Python-Werkzeuge über die Abhängigkeitsgruppe `supply-chain` in `pyproject.toml` und `uv.lock` (Installation mit `uv sync --locked --only-group supply-chain`), gitleaks über Version und Prüfsumme im Workflow, TypeScript über `apps/web/package-lock.json`, Actions über Commit-SHA. Die Jobs nutzen keinen Abhängigkeits-Cache.

Exit-Codes aller neuen Skripte unter `scripts/`: 0 bestanden, 1 Befund, 2 Prüfung nicht durchführbar (Werkzeug fehlt, Bericht unvollständig, Eingabe ungültig). Auch 2 macht den Job rot (fail closed).

## 3. Secret-Scan (S4b)

**Umfang.** `scripts/secret_scan.py scan --target history` prüft jeden Commit, der von `HEAD` aus erreichbar ist (`git log -p --full-history HEAD`). Auf einem Pull Request ist `HEAD` der Merge-Commit, geprüft werden also die Commits des Branches und von `main`; fremde Branches des Klons nicht. Der Job holt dafür die volle Historie (`fetch-depth: 0`); ein flacher Klon wird abgelehnt. `--target worktree` prüft die Dateien, die ins Repository gelangen können: alle versionierten Dateien und neue, nicht ignorierte Dateien (`git ls-files --cached --others --exclude-standard`), als Kopie in einem temporären Verzeichnis. Eine versionierte Datei wird auch dann geprüft, wenn ein Ignore-Muster auf sie passt. Ignorierte Dateien wie `.venv/`, `node_modules/`, `build/` oder `__pycache__/` werden nicht geprüft; lokal enthalten zum Beispiel die von pytest erzeugten `.pyc`-Dateien die kompilierten Testvektoren des Secret-Erkenners und würden sonst als Funde erscheinen. In der CI läuft der Scan auf einem frischen Checkout, der keine ignorierten Dateien enthält. Symbolische Links werden nicht verfolgt. Der Lauf dauert für die heutige Historie rund eine Sekunde, deshalb prüft schon jeder PR die ganze Historie (strenger als die CI-Stufen, die das für den Nachtlauf vorsehen).

**Optionen** (eine Stelle im Skript, gleich für CI und Selbsttest): `--redact` (keine Werte in Ausgabe und Bericht), `--ignore-gitleaks-allow` (Inline-Kommentare `gitleaks:allow` wirken nicht), eigener Exit-Code für Funde. Eine Datei `.gitleaksignore` wird abgelehnt. Die Ausgabe nennt Regel, Datei, Zeile und Commit, nie den Wert.

**Konfiguration** `.gitleaks.toml`: alle Standardregeln der gepinnten Version plus die Regel `gateway-ai-api-key` für das eigene Schlüsselformat (Präfix `gwk_`, acht Zeichen öffentlicher Teil, 43 Zeichen geheimer Teil, Entropie ab 3,5). Damit deckt die Pipeline das eigene Muster ab, das GitHub Secret Scanning beim persönlichen Konto nicht anbietet (Handbuch 16). Der Platzhalter `EXAMPLE_ONLY…` im OpenAPI-Vertrag liegt unter der Entropieschwelle.

**Ausnahmen** stehen nur in `.gitleaks.toml`, je Ausnahme mit Begründung, beschränkt auf die betroffenen Regeln und eine einzelne Datei, nie als breiter Pfad. Heute gibt es zwei:

| Datei | Regeln | Grund |
|---|---|---|
| `packages/privacy/tests/rules_scanner/test_recognizers.py` | `generic-api-key`, `discord-client-id` | Testvektoren des Secret-Erkenners; synthetisch und zur Laufzeit aus Teilen zusammengesetzt (Handbuch 14.3). Alle anderen Regeln, auch die Gateway-Regel, gelten weiter. |
| `tests/fixtures/recognizers/evasion/trennzeichen-leerraum.jsonl` | `generic-api-key` | Deutscher Hinweistext mit dem Wort «Token» neben einer Ziffernfolge; kein Geheimnis. |

**Selbsttest** (`secret_scan.py selftest`): Das Skript erzeugt zur Laufzeit zufällige Werte im Format eines GitHub-Tokens und eines Gateway-Schlüssels, schreibt sie in ein temporäres Git-Repository, den Token in eine versionierte Datei, auf die ein Ignore-Muster passt, den Schlüssel mit Inline-Kommentar `gitleaks:allow` in eine neue, noch nicht hinzugefügte Datei. Der Worktree-Scan muss mit der Repository-Konfiguration beide Regeln melden. In einem zweiten temporären Git-Repository werden die Werte eingecheckt und im nächsten Commit gelöscht; der Historien-Scan muss sie finden, der bereinigte Arbeitsbaum muss sauber sein. Kein Wert steht im Repository oder in der Ausgabe.

**Bei einem echten Fund** gilt Handbuch 14.4: als kompromittiert behandeln, an der Quelle widerrufen oder rotieren, dann aus dem aktuellen Stand entfernen. Die Historie bleibt in der Regel unverändert.

## 4. Abhängigkeitsprüfung (S4a)

**Python.** `scripts/check_vulnerabilities.py python` exportiert alle Pakete aus `uv.lock` (`uv export --locked --all-groups --no-emit-workspace`, also Laufzeit, Entwicklung und die Gruppe `supply-chain`) und entfernt die Umgebungsmarker, damit auch Pakete anderer Plattformen geprüft werden (zum Beispiel `colorama` für Windows). pip-audit prüft die exakten Versionen gegen OSV (`--vulnerability-service osv --no-deps --disable-pip --strict`); OSV enthält die PyPA-Datenbank, GitHub-Advisories und Einträge zu bösartigen Paketen. **Jeder Eintrag blockiert**, weil pip-audit keinen Schweregrad liefert. Das ist strenger als Tech-Stack 8.5 (kritisch und hoch in Laufzeitabhängigkeiten).

**Web.** `check_vulnerabilities.py npm --project apps/web --min-severity high` wertet `npm audit --package-lock-only --json` aus. **Hoch und kritisch blockieren**, für Laufzeit- und Entwicklungsabhängigkeiten (Build-Werkzeuge gehören zur Lieferkette). Mittel und niedrig werden aufgeführt, blockieren aber nicht (Hinweis gemäss CI-Stufen S4a).

**Bösartige Pakete** (OSV-Präfix `MAL-`) blockieren immer, unabhängig von Schwelle und Ausnahmeliste. Ein solcher Fund ist ein Sicherheitsvorfall (Tech-Stack 8.5): Version entfernen, Build-Umgebung als kompromittiert behandeln, Secrets rotieren.

**Fail closed.** Fehlt ein Paket im Bericht, überspringt pip-audit ein Paket, meldet npm einen Fehler oder ist der Bericht leer, endet die Prüfung mit Exit-Code 2. Beide Datenbanken werden über das Netz abgefragt; ist eine nicht erreichbar, ist der Job rot.

**Ausnahmeliste** `.github/supply-chain/vulnerability-ignores.toml`, zu Beginn leer. Erste Wahl ist immer eine bereinigte Version; danach Ersatz der Abhängigkeit oder Sperren der Funktion (Handbuch 10.1 Nr. 3). Ein Eintrag ist nur für einen Befund ohne brauchbare Korrektur oder einen nachweislich nicht betroffenen Pfad zulässig und braucht alle Felder:

| Feld | Inhalt |
|---|---|
| `ecosystem` | `pypi` oder `npm` |
| `package` | Paketname |
| `id` | Advisory-ID oder ein Alias (PYSEC, CVE, GHSA); `MAL-` ist nicht zulässig |
| `reason` | warum der Befund nicht behoben werden kann oder nicht betrifft (mindestens 20 Zeichen) |
| `ticket` | Ticket mit der Nachverfolgung |
| `expires` | Ablaufdatum, höchstens 30 Tage voraus (CI-Stufen Abschnitt 5, Annahme) |

Ein abgelaufener Eintrag gilt nicht mehr; der Befund blockiert wieder, und die Ausgabe warnt. Einträge ohne passenden Befund erzeugen eine Warnung.

## 5. SBOM (S4d)

`scripts/generate_sboms.py` erzeugt vier SBOMs im Format CycloneDX JSON:

| Datei | Inhalt | Erzeugung |
|---|---|---|
| `python-runtime.cdx.json` | Laufzeitabhängigkeiten | `uv sync --locked --no-dev` in eine temporäre Umgebung, dann `cyclonedx-py environment` (Spezifikation 1.6, reproduzierbar) |
| `python-dev.cdx.json` | Laufzeit und Gruppe `dev` | `uv sync --locked`, dann `cyclonedx-py environment` |
| `python-ci-tools.cdx.json` | Gruppe `supply-chain` | `cyclonedx-py environment` auf die Werkzeug-Umgebung |
| `web.cdx.json` | `apps/web` | `npm sbom --package-lock-only --sbom-format cyclonedx` (Spezifikation 1.5); Entwicklungspakete tragen die Eigenschaft `cdx:npm:package:development` |

Der Job lädt die SBOMs als Artefakt `sbom` hoch (90 Tage), auch wenn die Lizenzprüfung danach scheitert. Die SBOMs werden nicht eingecheckt. Ein leerer oder fehlender SBOM macht den Job rot.

Grenze: Die Python-SBOMs beschreiben installierte Linux-Umgebungen. Pakete, die nur auf anderen Plattformen installiert werden, fehlen darin (heute `colorama`); die Abhängigkeitsprüfung deckt sie ab. Der npm-SBOM enthält dagegen die optionalen Pakete aller Plattformen.

## 6. Lizenzprüfung (S4e)

`scripts/check_licenses.py` vergleicht jede Drittkomponente der SBOMs mit der Richtlinie `.github/supply-chain/license-policy.toml`. Grundlage ist die Lizenz-Policy SEC-STK-01 (Tech-Stack §6).

| Klasse | Lizenzen | Wirkung |
|---|---|---|
| Erlaubnisliste | MIT, BSD-2-Clause, BSD-3-Clause, ISC, Apache-2.0, PostgreSQL, Python-2.0, PSF-2.0, Unlicense, 0BSD, CC0-1.0, AFL-3.0, blessing; dazu `LicenseRef-BSD-unspecified` für Pakete, die nur den allgemeinen Klassifikator «BSD License» angeben | zulässig |
| verboten (Präfix) | GPL-, AGPL-, SSPL-, BUSL-, CC-BY-NC-, CC-BY-ND-, CC-BY-SA- | nie für Laufzeitcode; für Werkzeuge nur mit Ausnahme |
| alles andere | zum Beispiel MPL-2.0, LGPL, BlueOak-1.0.0, unbekannte oder fehlende Lizenz | nur mit dokumentierter Ausnahme |

**Auswertung.** Lizenzausdrücke werden nach SPDX gelesen: `A OR B` genügt eine zulässige Option, `A AND B` verlangt alle, `WITH` nur mit gelisteter Ausnahmeklausel (Richtlinie L-01, L-02). Präzise SPDX-Angaben haben Vorrang vor Trove-Klassifikatoren (PEP 639); Klassifikatoren werden über die Tabelle `license_names` abgebildet, nicht abbildbare Werte gelten als fehlend (L-05). Laufzeit und Werkzeuge werden getrennt bewertet (L-06): Komponenten des Python-Laufzeit-SBOMs und npm-Pakete ohne Entwicklungsmarke gelten als Laufzeit, alle anderen als `dev`. Pakete dieses Repositorys (`gateway`, `gw-privacy`, `gw-inference`, `fake-provider`) werden nur übersprungen, wenn der SBOM eine lokale Quelle zeigt; ein gleichnamiges Paket aus der Registry wird geprüft.

**Ausnahmen** stehen im Abschnitt `[[exceptions]]` der Richtlinie: Ökosystem, Paketnamen, die Lizenz genau so, wie sie im SBOM steht (ändert ein Paket seine Lizenz, passt die Ausnahme nicht mehr und die Prüfung scheitert wieder), Geltungsbereich (`runtime`, `dev`), Begründung und optional ein Ablaufdatum. Die Richtlinie wird beim Laden geprüft: Eine Ausnahme für eine erlaubte Lizenz, eine verbotene Lizenz für Laufzeitcode, ein fehlender Grund oder ein ungültiger Ausdruck machen den Job rot. Heutige Ausnahmen: `certifi` (MPL-2.0, Laufzeit, unverändert genutzt), `hypothesis`, `pathspec`, `fqdn` (MPL-2.0, nur Entwicklung), `lightningcss` mit seinen Plattformpaketen (MPL-2.0, nur Build) und `lru-cache` (BlueOak-1.0.0, nur Build). Nicht genutzte Ausnahmen erzeugen eine Warnung.

**Selbsttest** (`scripts/supply_chain_selftest.py licenses`): Synthetische SBOMs mit `planted-copyleft-fixture` (GPL-3.0-only) und `planted-unlicensed-fixture` (ohne Lizenz) müssen als Laufzeit- und als Entwicklungsabhängigkeit mit Exit-Code 1 scheitern, beide namentlich gemeldet; ein SBOM nur mit einem MIT-Paket muss bestehen. Die Unit-Tests in `tests/unit/supply_chain/test_check_licenses.py` prüfen Parser, Richtlinie, Ausnahmen und Exit-Codes.

## 7. SAST (S4c)

**Python: Ruff-Regelgruppe `S` statt Bandit.** Begründung: Die Regelgruppe ist aus Bandit abgeleitet, läuft bereits als blockierender Teil des Lints, hat dieselbe gepinnte Version aus `uv.lock` (kein zusätzliches Werkzeug in der Lieferkette) und eine einzige Unterdrückungssyntax mit Pflichtbegründung (`# noqa: S… - Begründung`). Tech-Stack §4.7 nennt sie als Alternative zu Bandit. Bandit-Prüfungen ohne Gegenstück in Ruff betreffen vor allem Bibliotheken, die hier nicht vorkommen (zum Beispiel PyTorch und Hugging Face). Der Job ruft `ruff check --select S .` ausdrücklich auf, damit das Gate nicht von der Lint-Auswahl in `pyproject.toml` abhängt. Dateiweise Ausnahmen: in Tests S101, S105, S106 (Assertions, synthetische Zugangsdaten), in `scripts/` S603, S607 (feste Werkzeugaufrufe ohne Shell). Alle Einzelunterdrückungen im Code tragen eine Begründung; drei bisher unbegründete wurden in diesem Schritt ergänzt. Der heutige Code hat keinen Befund.

**Web: eigene Regeln.** `apps/web/sast/rules.ts` liest den Syntaxbaum mit dem bereits gepinnten TypeScript-Compiler; es braucht kein zusätzliches Paket und kein Netz. Geprüft wird `apps/web/src` ohne Tests (`npm run sast`):

| Regel | Invariante | Meldet |
|---|---|---|
| `browser-storage` | INV-17 | `localStorage`, `sessionStorage`, `indexedDB`, Cache Storage (`caches`), `serviceWorker` |
| `html-injection` | INV-18 | `dangerouslySetInnerHTML`, `srcDoc`, Zuweisung an `innerHTML`, `outerHTML`, `srcdoc`, `insertAdjacentHTML`, `createContextualFragment`, `setHTMLUnsafe`, `document.write` |
| `code-execution` | – | `eval`, `Function`, `setTimeout` und `setInterval` mit Zeichenkette |
| `javascript-url` | INV-18 | Zeichenketten, die mit `javascript:` beginnen |

Eine begründete Ausnahme steht als Kommentar `// sast-allow <regel>: <begründung>` auf derselben Zeile oder direkt darüber. Ein Ausnahme-Kommentar ohne passenden Befund oder ohne Begründung ist selbst ein Befund. Heute gibt es eine Ausnahme: `src/look.ts` speichert nur den Namen des Erscheinungsbilds («mac» oder «windows») im `localStorage`, nie Inhalte (D1-15). Je Regel gibt es positive und negative Beispiele in `apps/web/sast/rules.test.ts` (SECX-16). Abweichung: INV-17 nennt ESLint-Verbote als Durchsetzung. ESLint mit Sicherheits-Plugins würde rund hundert Pakete in die Entwicklungs-Lieferkette bringen; die eigenen Regeln decken die Invarianten-Regeln ab. Eine breitere SAST für TypeScript ist offen (Abschnitt 10). `npm run sast` braucht Node 22.18 oder neuer (direkte Ausführung von TypeScript).

## 8. Lokal ausführen

```bash
uv sync --locked
UV_PROJECT_ENVIRONMENT=.supply-chain-tools uv sync --locked --only-group supply-chain

# Secret-Scan (gitleaks 8.30.1 mit geprüfter Prüfsumme, siehe Workflow)
python3 scripts/secret_scan.py --gitleaks /pfad/zu/gitleaks scan --target history
python3 scripts/secret_scan.py --gitleaks /pfad/zu/gitleaks scan --target worktree
python3 scripts/secret_scan.py --gitleaks /pfad/zu/gitleaks selftest

# Abhängigkeitsprüfung
python3 scripts/check_vulnerabilities.py python --pip-audit .supply-chain-tools/bin/pip-audit \
  --ignores .github/supply-chain/vulnerability-ignores.toml
python3 scripts/check_vulnerabilities.py npm --project apps/web --min-severity high \
  --ignores .github/supply-chain/vulnerability-ignores.toml
python3 scripts/supply_chain_selftest.py vulnerabilities --pip-audit .supply-chain-tools/bin/pip-audit

# SBOM und Lizenzen
python3 scripts/generate_sboms.py --tools .supply-chain-tools --output build/sbom
python3 scripts/check_licenses.py --policy .github/supply-chain/license-policy.toml \
  --runtime-sbom build/sbom/python-runtime.cdx.json --runtime-sbom build/sbom/web.cdx.json \
  --dev-sbom build/sbom/python-dev.cdx.json --dev-sbom build/sbom/python-ci-tools.cdx.json
python3 scripts/supply_chain_selftest.py licenses

# SAST
uv run --locked ruff check --select S .
cd apps/web && npm ci --ignore-scripts --no-audit --no-fund && npm run sast
```

`.supply-chain-tools/` und `build/` sind lokale Verzeichnisse; Git ignoriert beide.

## 9. Ausnahmen und Änderungen am Gate

| Ausnahme | Ort | Freigabe |
|---|---|---|
| Fehlalarm im Secret-Scan | `.gitleaks.toml`, `[[allowlists]]` je Regel und Datei | Security Engineer (CI-Stufen S4b) |
| Schwachstelle ohne Korrektur | `.github/supply-chain/vulnerability-ignores.toml` | Security Engineer |
| Lizenz ausserhalb der Erlaubnisliste | `.github/supply-chain/license-policy.toml`, `[[exceptions]]` | Prüfrolle Supply-Chain/Lizenz |
| SAST-Befund Python | `# noqa: S… - Begründung` an der Zeile | Code-Review, bei sensitiven Pfaden Security-Review |
| SAST-Befund Web | `// sast-allow <regel>: <begründung>` | Code-Review, bei sensitiven Pfaden Security-Review |

Jede neue Ausnahme, jede höhere Schwelle und jedes Entfernen oder Abschwächen eines Checks ist eine Lockerung (Handbuch 10.1 Nr. 5, 15.4): eigener PR mit Label `review:security`, Begründung, Ticket, Security-Review und Freigabe durch zwei Menschen. Workflows und die Dateien unter `.github/` sind sensitive Pfade (Handbuch 9.3).

## 10. Grenzen und offene Punkte

1. **Pflicht-Checks im Branch-Schutz.** Die vier Jobs blockieren den Merge erst, wenn der Owner sie im Branch-Schutz oder Ruleset von `main` als Pflicht-Checks einträgt (Handbuch 16, PROC-02 bis PROC-04). Namen: «secret scan (gitleaks)», «dependency audit (pip-audit, npm audit)», «SBOM and licence check», «SAST (ruff security rules, web rules)».
2. **Prüfsumme von gitleaks.** Die Prüfsumme stammt aus der Datei `checksums.txt` des Releases (geprüft am 16.12.2026). Ein Abgleich über die GitHub-Schnittstelle war in der Arbeitsumgebung nicht möglich.
3. **VEX.** Tech-Stack 8.5 verlangt Ausnahmen als VEX-Aussage zur SBOM. Die TOML-Liste enthält dieselben Angaben; die Überführung in VEX ist offen.
4. **SARIF.** Die CI-Stufen sehen SARIF-Berichte vor; die Jobs geben heute Text im Protokoll aus.
5. **Lizenzdaten.** Geprüft werden die Metadaten der Pakete. Ein Abgleich mit der `LICENSE`-Datei (L-04) und eine zweite Datenquelle (OSV-Scanner mit deps.dev, Spike LIC-01a) fehlen. Modelle (`models.lock`, S4e) gibt es im Repository noch nicht.
6. **BlueOak-1.0.0.** Die Abhängigkeitsrichtlinie stuft die Lizenz als erlaubt ein, SEC-STK-01 listet sie nicht. Bis zum Entscheid der Lizenzrolle gilt eine Ausnahme nur für das Build-Werkzeug `lru-cache`.
7. **TypeScript-SAST.** Die eigenen Regeln decken INV-17 und INV-18 ab, keine allgemeine Datenflussanalyse. Eine breitere Prüfung (zum Beispiel CodeQL) ist offen.
8. **`spikes/`.** Die Prototypen sind von Ruff ausgenommen (`extend-exclude`) und werden nicht ausgeliefert; die Regelgruppe `S` meldet dort 57 Stellen (Assertions, Zufallszahlen, ein URL-Aufruf).
9. **Nachtlauf.** Die tägliche Prüfung archivierter SBOMs gegen neue Schwachstellen (Tech-Stack 8.2) und Image-SBOM, Signatur und Provenance (S6) sind nicht umgesetzt.
10. **Bestehende Jobs.** zizmor meldet in den Jobs `web` und `e2e` den Standard-Cache von `setup-node` (Cache Poisoning). Die bestehenden Jobs bleiben in diesem Schritt unverändert; die neuen Jobs schalten den Cache aus.
