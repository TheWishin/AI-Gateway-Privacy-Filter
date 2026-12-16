# Lieferketten-Gate in der CI (SEC-01)

Version 0.4 · 16.12.2026 · Team Gateway AI — DevOps/Platform Engineer · Bezug: Release-Plan R0, Ticket SEC-01; Infrastrukturplanung 8.1 (Stufe S4); CI-Stufen [`ci-pipeline-stufen-und-pflichtpruefungen.md`](../design/platform/supply-chain/ci-pipeline-stufen-und-pflichtpruefungen.md) (S4a bis S4e); [Tech-Stack](../architecture/tech-stack-und-lizenzen.md) §4.7, §6, §8.5; Engineering-Handbuch 9.3, 10.1, 14.3, 14.4, 15.4

## 1. Zweck

SEC-01 verlangt Secret-Scan, Abhängigkeitsprüfung (SCA), SBOM, Lizenzprüfung und SAST als Merge-Gate. Abnahme laut Release-Plan: Ein bewusst eingebautes Test-Finding (Fake-Secret, Lizenzverstoss) blockiert den Merge. Umgesetzt ist das als vier Jobs im Workflow `ci` (`.github/workflows/ci.yml`). Jeder Job wird bei einem Befund rot. Jeder der vier Jobs enthält einen Selbsttest, der eingebaute Befunde erzeugt und verlangt, dass die Prüfung sie meldet; damit ist die Abnahme bei jedem Lauf nachgewiesen und nicht nur einmalig. Den Merge blockieren die Jobs erst, wenn sie im Branch-Schutz Pflicht-Checks sind (Abschnitt 10, Punkt 1).

Die übrigen Teile der Stufe S4 (IaC- und Compose-Policy S4f) sowie Image-SBOM, Signatur und Provenance (S6) sind nicht Teil dieses Schritts (Abschnitt 10).

## 2. Übersicht

| Job (Name des Checks) | Stufe | Werkzeug und Version | Blockiert bei | Selbsttest | Artefakt |
|---|---|---|---|---|---|
| `secret-scan` («secret scan (gitleaks)») | S4b | gitleaks 8.30.1, Release-Binary, SHA-256 geprüft; Standardregeln der Version im Repository | jedem Fund in der Historie (alle Commits ab `HEAD`, Merge-Commits eingeschlossen) oder im Arbeitsbaum | Fake-Token und Fake-Gateway-Schlüssel, zur Laufzeit erzeugt: Datei unter Ignore-Muster, Lockfile, SVG, neue Datei; Commit mit späterer Löschung, Merge-Commit, Octopus-Merge, Pfad mit `-diff` in `.gitattributes`, Datei mit NUL-Byte, Commit-Nachricht | – |
| `dependency-audit` («dependency audit (pip-audit, npm audit)») | S4a | pip-audit 2.10.1 mit OSV; npm audit (npm 10.9.9 aus Node 22.23.5) | Python: jedem bekannten Eintrag; npm: Schweregrad hoch und kritisch; `MAL-` immer | PyYAML 5.3 und minimist 1.2.5 müssen blockieren | – |
| `sbom-licenses` («SBOM and licence check») | S4d, S4e | cyclonedx-bom 9.0.1 (`cyclonedx-py`), `npm sbom`; eigenes Prüfskript | leerer oder fehlender SBOM; Lizenz nicht auf der Erlaubnisliste ohne passende Ausnahme | `planted-copyleft-fixture` (GPL-3.0-only), `planted-unlicensed-fixture` (ohne Lizenz) und `planted-conflict-fixture` (MIT neben GPL-Klassifikator) müssen scheitern | `sbom`: vier CycloneDX-JSON, 90 Tage |
| `sast` («SAST (ruff security rules, web rules)») | S4c | ruff 0.17.6, Regelgruppe `S` und PGH004; Prüfung der Unterdrückungen; eigene Web-Regeln mit TypeScript 5.9.3 | jedem Befund; Unterdrückung einer `S`-Regel ohne Begründung oder für eine ganze Datei | Shell-Aufruf und `eval` unter sechs Pfaden, pauschales `noqa`, unbegründete Unterdrückung (Modul, Stub, Notebook), Web-Komponente mit allen vier Regeln | – |

Alle Versionen sind fest, und ein Unit-Test (`tests/unit/supply_chain/test_gate_workflow.py`) hält jeden Befehl der vier Jobs mit seinen Argumenten fest (Schwelle von npm audit, Eingaben und Geltungsbereiche der Lizenzprüfung, Regelauswahl von Ruff, gitleaks-Version gleich der Version der Regeldatei, kein `continue-on-error`): Python-Werkzeuge über die Abhängigkeitsgruppe `supply-chain` in `pyproject.toml` und `uv.lock` (Installation mit `uv sync --locked --only-group supply-chain`), gitleaks über Version und Prüfsumme im Workflow, seine Standardregeln über die Datei im Repository (Abschnitt 3), Node.js 22.23.5 mit npm 10.9.9 über `node-version` in den drei Jobs mit Node.js (`dependency-audit`, `sbom-licenses`, `sast`), TypeScript über `apps/web/package-lock.json`, Actions über Commit-SHA. Die Jobs nutzen keinen Abhängigkeits-Cache. Die bestehenden Jobs `web` und `e2e` verwenden weiterhin die Hauptversion `22` (Abschnitt 10).

Derselbe Test hält fest, was darüber entscheidet, ob und wie ein Befehl läuft: die vollständige Bedingung (`if`) jedes Schritts (hinter dem Präfix `${{ !cancelled()` könnte eine Bedingung den Schritt sonst trotzdem überspringen), die Actions mit ihren Eingaben (Checkout ohne andere Revision, uv und Node.js in der festen Version ohne Cache) und das Installationsskript von gitleaks. Nicht erlaubt sind in einem Schritt der vier Jobs `shell` (eine Vorlage wie `true {0}` liefe statt des Befehls), `env` und `continue-on-error`; in den Jobs selbst `if`, `needs` (hängt ein Job von einem übersprungenen Job ab, wird er ebenfalls übersprungen, und ein übersprungener Pflicht-Check gilt als bestanden), `defaults`, `container`, `services` und `continue-on-error`; für den ganzen Workflow `defaults` und `env`.

Exit-Codes aller neuen Skripte unter `scripts/`: 0 bestanden, 1 Befund, 2 Prüfung nicht durchführbar (Werkzeug fehlt, Bericht unvollständig, Eingabe ungültig). Auch 2 macht den Job rot (fail closed).

## 3. Secret-Scan (S4b)

**Umfang.** `scripts/secret_scan.py scan --target history` prüft jeden Commit, der von `HEAD` aus erreichbar ist, Merge-Commits eingeschlossen (`git log -p --full-history --diff-merges=remerge --text --no-textconv HEAD`). Ohne `--diff-merges` zeigt `git log -p` für Merge-Commits keinen Diff; mit `remerge` prüft gitleaks, was ein Merge-Commit gegenüber der automatischen Zusammenführung seiner Eltern hinzufügt (Konfliktlösung oder zusätzliche Änderung). Alles andere stammt aus den Eltern-Commits und ist dort schon geprüft. Octopus-Merges (drei oder mehr Eltern) überspringt git bei `remerge` («Skipping remerge-diff for octopus merges»); ein zweiter gitleaks-Lauf prüft deshalb nur diese Merges, je als Diff gegen jeden Elternteil (`--min-parents=3 --diff-merges=separate`, sonst dieselben Optionen). Was ein Octopus-Merge über alle Eltern hinaus hinzufügt, erscheint dort einmal je Elternteil und wird einmal gemeldet; Inhalte aus einem Elternteil erscheinen dort erneut, mit dem SHA des Merges (eine Ausnahme mit `commits` muss dann auch diesen SHA nennen). Heute enthält die Historie keinen Octopus-Merge. Ohne `--text` gibt git für einen Pfad, den `.gitattributes` als `-diff` oder `binary` markiert, und für eine Datei mit NUL-Byte nur «Binary files differ» aus; ein solcher Eintrag (zum Beispiel die verbreitete Konvention `package-lock.json -diff`) würde die Historie dieser Pfade unsichtbar machen. `--no-textconv` verhindert, dass ein lokal konfigurierter Diff-Treiber den Patch umschreibt. gitleaks liest nur Patches, keine Commit-Nachrichten; das Skript prüft deshalb die Nachrichten derselben Commits in einem dritten Lauf (`git log --format=%B` über `gitleaks stdin`, gleiche Konfiguration und Optionen). Ein Fund in einer Nachricht erscheint als Datei «(commit message)» mit Commit und Zeile der Nachricht. Auf einem Pull Request ist `HEAD` der Merge-Commit, geprüft werden also die Commits des Branches und von `main`; fremde Branches des Klons nicht. Der Job holt dafür die volle Historie (`fetch-depth: 0`); ein flacher Klon wird abgelehnt. `--target worktree` prüft die Dateien, die ins Repository gelangen können: alle versionierten Dateien und neue, nicht ignorierte Dateien (`git ls-files --cached --others --exclude-standard`), als Kopie in einem temporären Verzeichnis. Eine versionierte Datei wird auch dann geprüft, wenn ein Ignore-Muster auf sie passt. Ignorierte Dateien wie `.venv/`, `node_modules/`, `build/` oder `__pycache__/` werden nicht geprüft; lokal enthalten zum Beispiel die von pytest erzeugten `.pyc`-Dateien die kompilierten Testvektoren des Secret-Erkenners und würden sonst als Funde erscheinen. In der CI läuft der Scan auf einem frischen Checkout, der keine ignorierten Dateien enthält. Symbolische Links werden nicht verfolgt. Der Lauf dauert für die heutige Historie (66 Commits, mit `--text` rund 17 MB) rund zwei Sekunden, deshalb prüft schon jeder PR die ganze Historie (strenger als die CI-Stufen, die das für den Nachtlauf vorsehen).

**Optionen** (eine Stelle im Skript, gleich für CI und Selbsttest): `--redact` (keine Werte in Ausgabe und Bericht), `--ignore-gitleaks-allow` (Inline-Kommentare `gitleaks:allow` wirken nicht), eigener Exit-Code für Funde. Eine Datei `.gitleaksignore` wird abgelehnt. Die Ausgabe nennt Regel, Datei, Zeile und Commit, nie den Wert.

**Konfiguration** `.gitleaks.toml`: die Standardregeln der gepinnten Version aus `.github/supply-chain/gitleaks-default-rules.toml` (`[extend] path`) plus die Regel `gateway-ai-api-key` für das eigene Schlüsselformat (Präfix `gwk_`, acht Zeichen öffentlicher Teil, 43 Zeichen geheimer Teil, Entropie ab 3,5). Damit deckt die Pipeline das eigene Muster ab, das GitHub Secret Scanning beim persönlichen Konto nicht anbietet (Handbuch 16). Der Platzhalter `EXAMPLE_ONLY…` im OpenAPI-Vertrag liegt unter der Entropieschwelle.

**Warum die Standardregeln im Repository liegen.** Mit `[extend] useDefault = true` übernimmt gitleaks auch die globale Pfad-Allowlist seiner eingebauten Konfiguration, und diese lässt sich nicht abschalten. Sie überspringt unter anderem Lockfiles (`package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`, `poetry.lock`, `go.sum` und weitere), SVG- und andere Bilddateien, Dokument- und Archivformate, `node_modules/`, `vendor/`, virtuelle Umgebungen, `*.dist-info/` und jeden Pfad, der `gitleaks.toml` enthält. Zugangsdaten in einer `resolved`-URL von `apps/web/package-lock.json` oder in einer SVG-Datei wären so nie gemeldet worden. Die Datei im Repository ist deshalb der Text von `config/gitleaks.toml` des Releases v8.30.1 (222 Regeln) mit eigenem Kopf und einer kurzen globalen Liste `paths`: übersprungen werden nur binäre Bild- und Schriftformate (bmp, gif, jpeg, png, tiff; eot, otf, ttf, woff, woff2). Die globale Liste `regexes` (Platzhalter wie `${VAR}`) und die Stoppwörter bleiben wie upstream.

**Schutz vor Abschwächung.** Vor jedem Lauf prüft `secret_scan.py` Folgendes; jede Abweichung endet mit Exit-Code 2:

1. Die Regeldatei ist genau die Ausgabe des Generators (`vendor-rules`): Kopf und globale Liste `paths` sind die erzeugten, ein zusätzlicher Pfad wie `^apps/` fällt auf. Der Upstream-Teil (alles ausser Kopf und Liste `paths`) kommt Byte für Byte im ausgeführten gitleaks-Binary vor, das seine Standardkonfiguration als Text enthält. Eine Handänderung an einer Regel oder ein Binary einer anderen Version fällt damit auf.
2. `.gitleaks.toml` enthält unter `[extend]` nur `path`, und dieser zeigt auf genau diese Regeldatei (kein `useDefault`, kein `disabledRules`, keine Zwischendatei); keine globale `[allowlist]` und keine Allowlist innerhalb einer Regel. Jede eigene Regel (`[[rules]]`) hat eine eigene ID: gitleaks führt eine Regel mit der ID einer Standardregel mit dieser zusammen, und schon ein einzelner Schlüssel (eine höhere `entropy`, ein `path` oder ein `regex`, das nichts trifft) schaltet die Standardregel ab; eine zweite Regel mit derselben ID ersetzt die erste. Beides wird abgelehnt.
3. Jede `[[allowlists]]` nennt höchstens drei Regeln in `targetRules` und in `paths` nur einzelne Dateien als verankerten, wörtlichen Pfad (`^pfad/datei\.txt$`, ohne Regex-Operatoren), der eine im Repository versionierte Datei bezeichnet. `commits`, `regexes` oder `stopwords` sind nur zusammen mit `condition = "AND"` zulässig, weil sonst jedes Kriterium allein genügen würde; `commits` nennt vollständige SHAs, und der Pfad einer solchen Ausnahme muss in einem dieser Commits liegen (die Datei kann im aktuellen Stand fehlen).

Unit-Tests halten die Liste der Ausnahmen und die IDs der eigenen Regeln fest (`test_repository_exceptions_are_pinned`, `test_repository_rules_are_pinned`; heute nur `gateway-ai-api-key`); eine neue oder breitere Ausnahme und eine neue Regel ändern also auch die Tests. Die Unit-Tests der Skripte laufen im Job «python (ruff, mypy, import-linter, pytest)», der deshalb ebenfalls Pflicht-Check sein muss (Abschnitt 10, Punkt 1).

**Nicht geprüft** werden binäre Bild- und Schriftdateien (Pfadmuster, heute 21 PNG-Dateien), Archive (gitleaks entpackt sie erst mit `--max-archive-depth` ab 1; das Gate setzt die Option nicht, heute liegt kein Archiv im Repository), im Arbeitsbaum Dateien, die gitleaks am Inhalt als Binärformat erkennt (MIME-Typ `application/*`, zum Beispiel PDF oder ausführbare Dateien), sowie Nachrichten annotierter Tags und Git-Notes. In der Historie wird jeder Diff als Text geprüft, auch der einer Binärdatei. Die zwei versionierten SVG-Dateien werden geprüft. Dateien in Git LFS würden ebenfalls nicht geprüft: In git läge nur eine Zeigerdatei, und der Checkout holt keine LFS-Objekte (`actions/checkout` mit dem Standard `lfs: false`). Das Repository nutzt kein LFS. Damit das nicht unbemerkt geschieht, bricht der Scan mit Exit-Code 2 ab, wenn eine `.gitattributes`-Datei in irgendeinem Verzeichnis das Attribut `filter` setzt (Git LFS, eine Verschlüsselung wie git-crypt oder ein anderer Filter, dessen Ausgabe git statt der Datei speichert): `--target worktree` prüft die `.gitattributes`-Dateien, die er scannt, `--target history` jede Version einer `.gitattributes`-Datei in einem Commit ab `HEAD`, auch eine später entfernte oder nur von einem Merge-Commit eingeführte. Gezählt wird jedes `filter=` ausserhalb eines Kommentars. Eine LFS-Zeigerdatei, die jemand mit einer nur lokalen Attributdatei (`.git/info/attributes`, `core.attributesFile`) eincheckt, erkennt der Scan nicht (Abschnitt 10, Punkt 8).

**Neue gitleaks-Version.** Version und Prüfsumme im Workflow ändern, `config/gitleaks.toml` des neuen Releases holen und die Regeldatei neu erzeugen:

```bash
python3 scripts/secret_scan.py vendor-rules --version <X.Y.Z> --upstream <pfad/zu/config/gitleaks.toml>
```

Das Skript übernimmt den Upstream-Text, setzt die kurze Pfadliste ein und bricht ab, wenn sich der Aufbau der Datei geändert hat. Danach Historie und Arbeitsbaum scannen; neue Funde werden wie jeder Fund behandelt (unten). Der Diff der Regeldatei gehört in den Review.

**Ausnahmen** stehen nur in `.gitleaks.toml`, je Ausnahme mit Begründung, beschränkt auf die betroffenen Regeln (höchstens drei) und einzelne versionierte Dateien als verankerter Pfad (`^…$`), nie als breiter Pfad; das Skript setzt das durch (oben, Punkt 3). Heute gibt es drei:

| Datei | Regeln | Grund |
|---|---|---|
| `packages/privacy/tests/rules_scanner/test_recognizers.py` | `generic-api-key`, `discord-client-id` | Testvektoren des Secret-Erkenners; synthetisch und zur Laufzeit aus Teilen zusammengesetzt (Handbuch 14.3). Alle anderen Regeln, auch die Gateway-Regel, gelten weiter. |
| `tests/fixtures/recognizers/evasion/trennzeichen-leerraum.jsonl` | `generic-api-key` | Deutscher Hinweistext mit dem Wort «Token» neben einer Ziffernfolge; kein Geheimnis. |
| `.github/supply-chain/gitleaks-default-rules.toml` | `aws-amazon-bedrock-api-key-short-lived` | Das Muster dieser Regel ist eine feste Zeichenkette und trifft deshalb die Regeldatei selbst. Upstream verdeckt das, indem jeder Pfad mit `gitleaks.toml` übersprungen wird. |

**Selbsttest** (`secret_scan.py selftest`): Das Skript erzeugt zur Laufzeit zufällige Werte im Format eines GitHub-Tokens und eines Gateway-Schlüssels und schreibt sie in ein temporäres Git-Repository: Tokens in eine versionierte Datei, auf die ein Ignore-Muster passt, in die `resolved`-URL eines npm-Lockfiles und in eine SVG-Datei, den Schlüssel mit Inline-Kommentar `gitleaks:allow` in eine neue, noch nicht hinzugefügte Datei. Der Worktree-Scan muss mit der Repository-Konfiguration alle vier Funde melden. In einem zweiten temporären Git-Repository werden Werte eingecheckt (auch in einem Lockfile) und im nächsten Commit gelöscht; ein Merge-Commit fügt eine Datei mit einem Token hinzu, die in keinem Eltern-Commit liegt, ein späterer Commit löscht sie; ebenso ein Octopus-Merge mit drei Eltern. Dazu kommen ein Token in einer Datei unter `ops/`, die später gelöscht wird und für die ein letzter Commit `ops/** -diff` in `.gitattributes` einträgt, ein Token in einer Textdatei mit NUL-Byte (für git binär), ebenfalls später gelöscht, und ein Token in einer Commit-Nachricht. Der Historien-Scan muss alle acht Funde melden, der bereinigte Arbeitsbaum muss sauber sein. Kein Wert steht im Repository oder in der Ausgabe. Gegenprobe am 16.12.2026: Mit der früheren Konfiguration (`useDefault`) fehlen Lockfile und SVG, ohne `--diff-merges=remerge` fehlt der Merge-Commit, ohne den zweiten Lauf für Octopus-Merges der Octopus-Merge, ohne `--text` fehlen der Pfad mit `-diff` und die Datei mit NUL-Byte; der Selbsttest scheitert in allen Fällen.

**Bei einem echten Fund** gilt Handbuch 14.4: als kompromittiert behandeln, an der Quelle widerrufen oder rotieren, dann aus dem aktuellen Stand entfernen. Die Historie bleibt in der Regel unverändert. Liegt der Wert schon in einem Commit auf `main`, bleibt der Historien-Scan danach in jedem PR rot, bis eine Ausnahme für genau diesen Fund eingetragen ist:

1. Vorfall-Ticket anlegen und den Widerruf oder die Rotation dort nachweisen. Erst danach folgt die Ausnahme.
2. In `.gitleaks.toml` eine Ausnahme nur für diesen Fund eintragen: `condition = "AND"`, `commits` mit dem vollständigen SHA des gemeldeten Commits, `targetRules` mit der gemeldeten Regel und `paths` mit dem exakten Pfad als verankertem Muster (`^config/deploy\.env$`); die Datei muss in diesem Commit liegen, im aktuellen Stand darf sie fehlen. In `description` Ticket, Datum des Widerrufs und Freigabe.
3. Den Historien-Scan lokal wiederholen. Ist eine spezifische Regel ausgenommen, kann eine allgemeine Regel (zum Beispiel `generic-api-key`) dieselbe Stelle melden; sie gehört dann ebenfalls in `targetRules`.
4. Eigener PR mit Label `review:security` und Freigabe durch den Security Engineer (Abschnitt 9).

```toml
[[allowlists]]
description = """Revoked GitHub token in a deployment file, incident <ticket>, revoked on \
<date>, approved by the Security Engineer."""
condition = "AND"
commits = ["<vollständiger Commit-SHA>"]
targetRules = ["github-pat", "generic-api-key"]
paths = ['''^config/deploy\.env$''']
```

Mit `condition = "AND"` gilt die Ausnahme nur, wenn Commit, Pfad und Regel zutreffen; derselbe Wert in einem anderen Commit oder einer anderen Datei wird weiter gemeldet, und im Arbeitsbaum (ohne Commit) wirkt die Ausnahme nicht. Das Verhalten ist mit gitleaks 8.30.1 an einem synthetischen Repository geprüft (16.12.2026). Gleich wird ein alter Fehlalarm behandelt, den eine neue gitleaks-Version in der Historie findet: Begründung statt Widerruf, Freigabe durch den Security Engineer.

**Fund in einer Commit-Nachricht.** Dafür gibt es keine Ausnahme: `gitleaks stdin` liefert zu einem Fund weder Commit noch Datei, und eine Ausnahme verlangt einen wörtlichen Dateipfad. Eine eigene Ausnahmeart für Nachrichten (Commit-SHA und Regel) ist bewusst nicht vorgesehen; sie wäre ein zusätzlicher Weg am Scan vorbei, für einen Fall, der sich vor dem Merge vermeiden lässt. Im PR fällt ein Fund in der Nachricht eines Branch-Commits auf; der Autor schreibt die Nachricht neu (`git commit --amend` oder `git rebase -i` mit `reword`) und pusht den Branch erneut, bevor er nach `main` kommt. Die Nachricht des Merge- oder Squash-Commits auf `main` entsteht erst beim Merge, meist aus Titel und Beschreibung des PRs, und wird erst danach geprüft; wer mergt, übernimmt deshalb keine Werte in diese Nachricht. Liegt ein Fund schon in einer Nachricht auf `main`, bleibt der Historien-Scan in jedem PR rot, bis der Commit nicht mehr von `HEAD` erreichbar ist, also bis die Historie von `main` neu geschrieben ist:

1. Ist der Wert echt, gilt Handbuch 14.4: als kompromittiert behandeln, widerrufen oder rotieren, Vorfall-Ticket.
2. Der Security Engineer bewertet den Fund (echt oder Fehlalarm), hält das im Ticket fest und beantragt das Umschreiben.
3. Über das Umschreiben der Historie von `main` entscheidet der Owner, und nur er führt es aus (Handbuch 14.4 Punkt 4; der Schutz vor Force-Push wird dafür vorübergehend aufgehoben, eine Lockerung nach 15.4; Agenten führen keinen Force-Push aus, 15.2). Danach werden offene Branches auf die neue Historie gebracht.

Bis dahin bleibt der Check rot; er wird weder abgeschaltet noch übersprungen.

## 4. Abhängigkeitsprüfung (S4a)

**Python.** `scripts/check_vulnerabilities.py python` exportiert alle Pakete aus `uv.lock` (`uv export --locked --all-packages --all-extras --all-groups --no-emit-workspace`, also Laufzeit, die Extras aller Workspace-Mitglieder, Entwicklung, die Gruppe `supply-chain` und jede weitere Gruppe; ein Unit-Test vergleicht den Export mit den Einträgen `[[package]]` in `uv.lock`) und entfernt die Umgebungsmarker, damit auch Pakete anderer Plattformen geprüft werden (zum Beispiel `colorama` für Windows). Jede Zeile des Exports muss die Form `name==version` haben, sonst endet die Prüfung mit Exit-Code 2. Löst `uv.lock` ein Paket für verschiedene Umgebungen in verschiedenen Versionen auf, steht es mehrfach im Export, und jede Version wird geprüft. Weil pip-audit eine Datei mit zwei Versionen desselben Pakets ablehnt, verteilt das Skript die Versionen auf mehrere Anforderungsdateien und ruft pip-audit je Datei auf; heute genügt eine Datei (79 Pakete). pip-audit prüft die exakten Versionen gegen OSV (`--vulnerability-service osv --no-deps --disable-pip --strict`); OSV enthält die PyPA-Datenbank, GitHub-Advisories und Einträge zu bösartigen Paketen. **Jeder Eintrag blockiert**, weil pip-audit keinen Schweregrad liefert. Das ist strenger als Tech-Stack 8.5 (kritisch und hoch in Laufzeitabhängigkeiten).

**Web.** `check_vulnerabilities.py npm --project apps/web --min-severity high` wertet `npm audit --package-lock-only --json` aus. **Hoch und kritisch blockieren**, für Laufzeit- und Entwicklungsabhängigkeiten (Build-Werkzeuge gehören zur Lieferkette). Mittel und niedrig werden aufgeführt, blockieren aber nicht (Hinweis gemäss CI-Stufen S4a).

**Bösartige Pakete** (OSV-Präfix `MAL-`) blockieren immer, unabhängig von Schwelle und Ausnahmeliste. Ein solcher Fund ist ein Sicherheitsvorfall (Tech-Stack 8.5): Version entfernen, Build-Umgebung als kompromittiert behandeln, Secrets rotieren.

**Fail closed.** Fehlt ein Paket in einem Bericht, überspringt pip-audit ein Paket, meldet npm einen Fehler oder ist ein Bericht leer, endet die Prüfung mit Exit-Code 2. Beide Datenbanken werden über das Netz abgefragt; ist eine nicht erreichbar, ist der Job rot.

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
| `python-dev.cdx.json` | alles, was `uv.lock` unter Linux installiert: Laufzeit, alle Abhängigkeitsgruppen (heute `dev` und `supply-chain`) und alle Extras aller Workspace-Mitglieder | `uv sync --locked --all-packages --all-extras --all-groups`, dann `cyclonedx-py environment` |
| `python-ci-tools.cdx.json` | Gruppe `supply-chain` | `cyclonedx-py environment` auf die Werkzeug-Umgebung |
| `web.cdx.json` | `apps/web` | `npm sbom --package-lock-only --sbom-format cyclonedx` (Spezifikation 1.5); Entwicklungspakete tragen die Eigenschaft `cdx:npm:package:development` |

Ein Paket in einer neuen Abhängigkeitsgruppe oder einem Extra steht damit im Entwicklungs-SBOM und wird als `dev` geprüft (eine verbotene oder nicht gelistete Lizenz braucht eine Ausnahme); Laufzeit ist nur, was `uv sync --no-dev` installiert, derselbe Befehl wie im Container-Image. Ein Unit-Test (`tests/unit/supply_chain/test_generate_sboms.py`) hält die Optionen beider Umgebungen fest. Der Job lädt die SBOMs als Artefakt `sbom` hoch (90 Tage), auch wenn die Lizenzprüfung danach scheitert. Die SBOMs werden nicht eingecheckt. Ein leerer oder fehlender SBOM macht den Job rot.

Grenze: Die Python-SBOMs beschreiben installierte Linux-Umgebungen. Pakete, die nur auf anderen Plattformen installiert werden, fehlen darin, heute nur `colorama` (Windows). Die Abhängigkeitsprüfung deckt sie ab, die Lizenzprüfung nicht (Abschnitt 10, Punkt 6). Der npm-SBOM enthält dagegen die optionalen Pakete aller Plattformen.

## 6. Lizenzprüfung (S4e)

`scripts/check_licenses.py` vergleicht jede Drittkomponente der SBOMs mit der Richtlinie `.github/supply-chain/license-policy.toml`. Grundlage ist die Lizenz-Policy SEC-STK-01 (Tech-Stack §6).

| Klasse | Lizenzen | Wirkung |
|---|---|---|
| Erlaubnisliste | MIT, BSD-2-Clause, BSD-3-Clause, ISC, Apache-2.0, PostgreSQL, Python-2.0, PSF-2.0, Unlicense, 0BSD, CC0-1.0, AFL-3.0, blessing; dazu `LicenseRef-BSD-unspecified` für Pakete, die nur den allgemeinen Klassifikator «BSD License» angeben | zulässig |
| review-pflichtig (Präfix, `review_required_prefixes`) | MPL-2.0, LGPL-, CC-BY-4.0 | nur mit dokumentierter Ausnahme; als einzige Klasse auch für Laufzeitcode |
| verboten (Präfix, `denied_prefixes`) | GPL-, AGPL-, SSPL-, BUSL-, CC-BY-NC-, CC-BY-ND-, CC-BY-SA- | nie für Laufzeitcode; für Werkzeuge nur mit Ausnahme |
| alles andere | zum Beispiel BlueOak-1.0.0, EUPL-1.2, OSL-3.0, RSAL, Commons Clause, unbekannte oder fehlende Lizenz | nie für Laufzeitcode; für Werkzeuge nur mit Ausnahme |

RSAL und Commons Clause stehen in SEC-STK-01 auf der Denylist. Sie haben kein SPDX-Präfix (Commons Clause ist keine SPDX-Ausnahmeklausel, `WITH Commons-Clause` gilt deshalb als nicht gelistet) und fallen in die letzte Klasse, mit derselben Wirkung wie verbotene Lizenzen.

**Auswertung.** Lizenzausdrücke werden nach SPDX gelesen: `A OR B` genügt eine zulässige Option, `A AND B` verlangt alle, `WITH` nur mit gelisteter Ausnahmeklausel (Richtlinie L-01, L-02). Alle Lizenzangaben eines Pakets gelten zusammen (`AND`). cyclonedx-py wendet PEP 639 selbst an: Hat ein Paket ein Feld `License-Expression`, steht nur dieser Ausdruck im SBOM. Mehrere Angaben stammen deshalb aus den älteren Metadaten (Feld `License` und Trove-Klassifikatoren), die gleich verbindlich sind; `License: MIT` neben einem GPL-Klassifikator ist ein Widerspruch und scheitert. Klassifikatoren werden über die Tabelle `license_names` abgebildet; nennt ein Klassifikator dieselbe Lizenz wie eine andere Angabe des Pakets, fällt er weg. Nicht abbildbare Werte gelten wie eine unbekannte Lizenz (L-05). Laufzeit und Werkzeuge werden getrennt bewertet (L-06): Komponenten des Python-Laufzeit-SBOMs und npm-Pakete ohne Entwicklungsmarke gelten als Laufzeit, alle anderen als `dev`. Pakete dieses Repositorys (`gateway`, `gw-privacy`, `gw-inference`, `fake-provider`) werden nur übersprungen, wenn der SBOM eine lokale Quelle zeigt; ein gleichnamiges Paket aus der Registry wird geprüft. Die Liste `first_party.names` muss genau den Mitgliedern des uv-Workspace entsprechen (`[tool.uv.workspace]` in `pyproject.toml`), sonst endet die Prüfung mit Exit-Code 2; sie kann so kein anderes Paket, etwa eines ohne Lizenzangabe, von der Prüfung ausnehmen.

**Ausnahmen** stehen im Abschnitt `[[exceptions]]` der Richtlinie: Ökosystem, Paketnamen, die Lizenz genau so, wie sie im SBOM steht (ändert ein Paket seine Lizenz, passt die Ausnahme nicht mehr und die Prüfung scheitert wieder), Geltungsbereich (`runtime`, `dev`), Begründung und optional ein Ablaufdatum. Die Richtlinie wird beim Laden geprüft: Eine Ausnahme für eine erlaubte Lizenz, eine Laufzeit-Ausnahme für eine Lizenz, die nicht review-pflichtig ist (verboten, nicht gelistet, unbekannt oder fehlend), ein fehlender Grund oder ein ungültiger Ausdruck machen den Job rot. Heutige Ausnahmen: `certifi` (MPL-2.0, Laufzeit, unverändert genutzt), `hypothesis`, `pathspec`, `fqdn` (MPL-2.0, nur Entwicklung), `lightningcss` mit seinen Plattformpaketen (MPL-2.0, nur Build) und `lru-cache` (BlueOak-1.0.0, nur Build). Nicht genutzte Ausnahmen erzeugen eine Warnung.

**Selbsttest** (`scripts/supply_chain_selftest.py licenses`): Synthetische SBOMs mit `planted-copyleft-fixture` (GPL-3.0-only), `planted-unlicensed-fixture` (ohne Lizenz) und `planted-conflict-fixture` (SPDX-Angabe MIT neben dem Klassifikator «GNU General Public License (GPL)») müssen als Laufzeit- und als Entwicklungsabhängigkeit mit Exit-Code 1 scheitern, alle namentlich gemeldet; ein SBOM nur mit einem MIT-Paket muss bestehen. Die Unit-Tests in `tests/unit/supply_chain/test_check_licenses.py` prüfen Parser, Richtlinie, Klassen, Ausnahmen und Exit-Codes.

## 7. SAST (S4c)

**Python: Ruff-Regelgruppe `S` statt Bandit.** Begründung: Die Regelgruppe ist aus Bandit abgeleitet, läuft bereits als blockierender Teil des Lints, hat dieselbe gepinnte Version aus `uv.lock` (kein zusätzliches Werkzeug in der Lieferkette) und eine einzige Unterdrückungssyntax. Tech-Stack §4.7 nennt sie als Alternative zu Bandit. Bandit-Prüfungen ohne Gegenstück in Ruff betreffen vor allem Bibliotheken, die hier nicht vorkommen (zum Beispiel PyTorch und Hugging Face). Der Job ruft `ruff check --select S,PGH004 .` ausdrücklich auf, damit das Gate nicht von der Lint-Auswahl in `pyproject.toml` abhängt. PGH004 verbietet pauschale Unterdrückungen ohne Regelcodes (`# noqa`, `# ruff: noqa`), die auch die Regelgruppe `S` treffen würden. Dateiweise Ausnahmen stehen nur in den `per-file-ignores` von `pyproject.toml`: in Tests S101, S105, S106 (Assertions, synthetische Zugangsdaten), in `scripts/` S603, S607 (feste Werkzeugaufrufe ohne Shell). Die Auswahl `--select` des Jobs ersetzt `select` und `ignore` der Konfiguration, nicht aber dateiweise Ausnahmen und Ausschlüsse. Ein Unit-Test (`TestRuffConfiguration` in `tests/unit/supply_chain/test_sast.py`) hält deshalb die Einträge mit Regeln der Gruppe `S` (oder `ALL`) in `per-file-ignores` und die Ausschlüsse (`extend-exclude`: `spikes`, `apps/web`, `docs`) fest und verlangt, dass nichts sonst die Regelgruppe abschalten kann: kein `exclude`, `include` oder `extend`, keine Einstellungen `flake8-bandit`, keine Regel der Gruppe `S` in `ignore` und keine zweite Ruff-Konfiguration (`ruff.toml`, `.ruff.toml` oder `[tool.ruff]` in einem anderen `pyproject.toml`; Ruff nutzt für jede Datei die nächstgelegene Konfiguration). Zudem fragt er Ruff, welche Dateien der Befehl des Jobs prüft (`--show-files`), und verlangt jede versionierte Python-Datei ausserhalb dieser Ausschlüsse: Ruff überspringt auch eine versionierte Datei, auf die ein Muster in einer `.gitignore`, einer Datei `.ignore` oder in `.git/info/exclude` passt. Der heutige Code hat keinen Befund.

**Unterdrückungen mit Pflichtbegründung.** Ruff akzeptiert `# noqa: S…` auch ohne Begründung. `scripts/check_sast_suppressions.py` prüft deshalb alle versionierten und alle neuen, nicht ignorierten Dateien, die Ruff prüft: Python-Module (`.py`), Stubs (`.pyi`) und die Code-Zellen von Jupyter-Notebooks (`.ipynb`, ohne IPython-Magics und Shell-Aufrufe am Anfang einer logischen Zeile; eine Fortsetzungszeile in Klammern oder nach einem Backslash, die mit `%` oder `!` beginnt, etwa ein `%`-Operator oder `!=`, ist wie für IPython und Ruff Python und wird geprüft): Eine Unterdrückung einer `S`-Regel an einer Zeile braucht nach den Codes eine Begründung von mindestens zehn Zeichen (`# noqa: S324 - Begründung`), und dateiweite Unterdrückungen einer `S`-Regel oder ohne Regelcodes (`# ruff: noqa: S…`, `# flake8: noqa`) sind verboten. Gewertet werden nur Kommentare, nicht Text in Zeichenketten. Drei bisher unbegründete Unterdrückungen wurden in diesem Schritt begründet.

**Web: eigene Regeln.** `apps/web/sast/rules.ts` liest den Syntaxbaum mit dem bereits gepinnten TypeScript-Compiler; es braucht kein zusätzliches Paket und kein Netz. Geprüft wird `apps/web/src` ohne Tests (`npm run sast`):

| Regel | Invariante | Meldet |
|---|---|---|
| `browser-storage` | INV-17 | `localStorage`, `sessionStorage`, `indexedDB`, Cache Storage (`caches`), `serviceWorker` |
| `html-injection` | INV-18 | `dangerouslySetInnerHTML`, `srcDoc`, Zuweisung an `innerHTML`, `outerHTML`, `srcdoc`, `insertAdjacentHTML`, `createContextualFragment`, `setHTMLUnsafe`, `document.write` |
| `code-execution` | – | `eval`, `Function`, `setTimeout` und `setInterval` mit Zeichenkette |
| `javascript-url` | INV-18 | Zeichenketten, die mit `javascript:` beginnen |

Eine begründete Ausnahme steht als Kommentar `// sast-allow <regel>: <begründung>` auf derselben Zeile oder direkt darüber. Ein Ausnahme-Kommentar ohne passenden Befund oder ohne Begründung ist selbst ein Befund. Heute gibt es eine Ausnahme: `src/look.ts` speichert nur den Namen des Erscheinungsbilds («mac» oder «windows») im `localStorage`, nie Inhalte (D1-15). Je Regel gibt es positive und negative Beispiele in `apps/web/sast/rules.test.ts` (SECX-16). Abweichung: INV-17 nennt ESLint-Verbote als Durchsetzung. ESLint mit Sicherheits-Plugins würde rund hundert Pakete in die Entwicklungs-Lieferkette bringen; die eigenen Regeln decken die Invarianten-Regeln ab. Eine breitere SAST für TypeScript ist offen (Abschnitt 10). `npm run sast` braucht Node 22.18 oder neuer (direkte Ausführung von TypeScript); `node sast/check.mjs --source <verzeichnis>` prüft ein anderes Verzeichnis (für den Selbsttest).

**Selbsttest** (`scripts/supply_chain_selftest.py sast`, letzter Schritt des Jobs). Ruff liest die Konfiguration aus `pyproject.toml`; eine dateiweise Ausnahme (`"**" = ["S"]` in `per-file-ignores`) oder ein Ausschluss (`extend-exclude`) könnte die Regelgruppe für ganze Bereiche abschalten, ohne dass der Job rot wird. Der Selbsttest gibt Ruff deshalb über die Standardeingabe einen Aufruf von `subprocess.call` mit `shell=True` und einen `eval`-Aufruf unter sechs Pfaden (je eine Datei in `apps/gateway/src/gateway/`, `packages/privacy/src/gw_privacy/`, `packages/inference/src/gw_inference/`, `tools/fake_provider/src/fake_provider/`, `scripts/` und `tests/`) und verlangt S602 und S307 für jeden Pfad, dazu PGH004 für ein pauschales `# noqa`; eine saubere Datei muss bestehen. Die Unterdrückungsprüfung muss eine Unterdrückung ohne Begründung (in einem Modul, einem Stub und einer Notebook-Zelle) und eine dateiweite Unterdrückung melden und eine begründete annehmen. Die Web-Regeln müssen in einer eingebauten Komponente alle vier Regeln melden; eine saubere Komponente muss bestehen. Gegenprobe am 16.12.2026: Mit `"**" = ["S"]` scheitern alle sechs Pfade, mit einem Ausschluss von `packages/privacy` scheitert dieser Pfad. Eine Ausnahme für einen Teilbereich wie `"apps/gateway/src/gateway/api/**" = ["S"]` oder ein Ignore-Muster für diesen Bereich trifft keinen der sechs Pfade; beides fällt den Unit-Tests zur Ruff-Konfiguration auf (oben). Die Unit-Tests stehen in `tests/unit/supply_chain/test_sast.py`; ein Test hält die Regelauswahl des Jobs und des Selbsttests gleich.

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

# SAST (der Selbsttest braucht die installierten Web-Abhängigkeiten)
uv run --locked ruff check --select S,PGH004 .
python3 scripts/check_sast_suppressions.py
(cd apps/web && npm ci --ignore-scripts --no-audit --no-fund && npm run sast)
uv run --locked python3 scripts/supply_chain_selftest.py sast
```

`.supply-chain-tools/` und `build/` sind lokale Verzeichnisse; Git ignoriert beide.

## 9. Ausnahmen und Änderungen am Gate

| Ausnahme | Ort | Freigabe |
|---|---|---|
| Fehlalarm im Secret-Scan | `.gitleaks.toml`, `[[allowlists]]` je Regel und Datei | Security Engineer (CI-Stufen S4b) |
| Echter Fund in der Historie, nach Widerruf; alter Fehlalarm nach einem Update | `.gitleaks.toml`, `[[allowlists]]` mit `condition = "AND"`, Commit, Regel und Datei (Abschnitt 3) | Security Engineer, mit Vorfall-Ticket |
| Fund in einer Commit-Nachricht auf `main` | keine Ausnahme möglich; Umschreiben der Historie von `main` (Abschnitt 3) | Owner, nach Bewertung durch den Security Engineer, mit Vorfall-Ticket |
| Schwachstelle ohne Korrektur | `.github/supply-chain/vulnerability-ignores.toml` | Security Engineer |
| Lizenz ausserhalb der Erlaubnisliste | `.github/supply-chain/license-policy.toml`, `[[exceptions]]` | Prüfrolle Supply-Chain/Lizenz |
| SAST-Befund Python | `# noqa: S… - Begründung` an der Zeile; dateiweit nur über `per-file-ignores` in `pyproject.toml` | Code-Review, bei sensitiven Pfaden Security-Review |
| SAST-Befund Web | `// sast-allow <regel>: <begründung>` | Code-Review, bei sensitiven Pfaden Security-Review |

Jede neue Ausnahme, jede höhere Schwelle und jedes Entfernen oder Abschwächen eines Checks ist eine Lockerung (Handbuch 10.1 Nr. 5, 15.4): eigener PR mit Label `review:security`, Begründung, Ticket, Security-Review und Freigabe durch zwei Menschen. Sensitive Pfade sind (Handbuch 9.3, Zeile «CI und Infrastruktur») die Workflows und alle anderen Dateien unter `.github/`, `.gitleaks.toml`, `.gitattributes`, `scripts/`, `apps/web/sast/` und der Abschnitt `[tool.ruff]` in `pyproject.toml`. Die Inline-Ausnahmen `# noqa: S…` und `// sast-allow` können in jeder Datei stehen; sie prüft der Code-Review im Sicherheitsinvarianten-Kurzcheck.

## 10. Grenzen und offene Punkte

1. **Pflicht-Checks im Branch-Schutz (Abnahme offen).** Die vier Jobs blockieren den Merge erst, wenn sie im Branch-Schutz oder Ruleset von `main` als Pflicht-Checks eingetragen sind. Am 16.12.2026 ist `main` nicht geschützt; die Abnahme von SEC-01 («Pipeline blockiert Findings», Gate G-R0) ist bis dahin nicht erfüllt. Zuständig ist der Owner, im Rahmen von PROC-02 (Handbuch 16, Termin «vor R0.1»); Agenten dürfen den Branch-Schutz nicht ändern (Handbuch 15.2). Namen der Checks: «secret scan (gitleaks)», «dependency audit (pip-audit, npm audit)», «SBOM and licence check», «SAST (ruff security rules, web rules)». Pflicht sein muss auch «python (ruff, mypy, import-linter, pytest)»: Er führt die Unit-Tests der Gate-Skripte aus (`tests/unit/supply_chain`), die die Argumente der Gate-Jobs, die Liste der Secret-Scan-Ausnahmen, die Prüfung der Richtlinie und den Export aus `uv.lock` festhalten; ohne ihn bliebe eine Abschwächung dort unbemerkt. Nachweis danach: lesende Abfrage der Einstellungen und ein Wegwerf-PR mit einem zur Laufzeit erzeugten Fake-Token, dessen Merge-Schaltfläche gesperrt sein muss; der PR wird geschlossen, nie gemergt, und sein Branch gelöscht.
2. **Prüfsumme von gitleaks.** Die Prüfsumme stammt aus der Datei `checksums.txt` des Releases (geprüft am 16.12.2026). Ein Abgleich über die GitHub-Schnittstelle war in der Arbeitsumgebung nicht möglich.
3. **VEX.** Tech-Stack 8.5 verlangt Ausnahmen als VEX-Aussage zur SBOM. Die TOML-Liste enthält dieselben Angaben; die Überführung in VEX ist offen.
4. **SARIF.** Die CI-Stufen sehen SARIF-Berichte vor; die Jobs geben heute Text im Protokoll aus.
5. **Lizenzdaten.** Geprüft werden die Metadaten der Pakete. Ein Abgleich mit der `LICENSE`-Datei (L-04) und eine zweite Datenquelle (OSV-Scanner mit deps.dev, Spike LIC-01a) fehlen. Modelle (`models.lock`, S4e) gibt es im Repository noch nicht.
6. **Plattformpakete ohne Lizenzprüfung.** Pakete, die nur auf anderen Plattformen installiert werden, fehlen in den Python-SBOMs und damit in der Lizenzprüfung (Abschnitt 5). Heute betrifft das nur `colorama` 0.4.6 (Windows); laut PyPI gibt das Paket nur den Klassifikator «BSD License» an, der nach der Richtlinie zulässig ist (von Hand geprüft am 16.12.2026). Ein neues Paket dieser Art fällt im Gate nicht auf; offen ist eine Lizenzquelle für den ganzen Lock (zum Beispiel SBOM aus `uv.lock`).
7. **BlueOak-1.0.0.** Die Abhängigkeitsrichtlinie stuft die Lizenz als erlaubt ein, SEC-STK-01 listet sie nicht. Bis zum Entscheid der Lizenzrolle gilt eine Ausnahme nur für das Build-Werkzeug `lru-cache`.
8. **Archive, Binärdateien, LFS und Metadaten im Secret-Scan.** Archive, binäre Bild- und Schriftdateien und im Arbeitsbaum am Inhalt erkannte Binärdateien werden nicht geprüft (Abschnitt 3). Kommt ein Archiv ins Repository, ist `--max-archive-depth` zu prüfen. Inhalte in Git LFS prüft der Scan nicht; er lehnt deshalb jedes Attribut `filter` in einer `.gitattributes`-Datei ab (Abschnitt 3). Soll LFS genutzt werden, braucht es zuerst eine Prüfung der LFS-Objekte aller Commits. Eine Zeigerdatei, die mit einer nur lokalen Attributdatei eingecheckt wurde, fällt nicht auf; ihr Inhalt läge nur auf dem LFS-Server. gitleaks selbst prüft nur Patches; Commit-Nachrichten prüft das Skript in einem eigenen Lauf, Nachrichten annotierter Tags und Git-Notes nicht. In der Historie gilt eine Textdatei mit NUL-Byte für git als binär; `--text` macht auch ihren Diff prüfbar.
9. **TypeScript-SAST.** Die eigenen Regeln decken INV-17 und INV-18 ab, keine allgemeine Datenflussanalyse. Eine breitere Prüfung (zum Beispiel CodeQL) ist offen.
10. **`spikes/`.** Die Prototypen sind von Ruff ausgenommen (`extend-exclude`) und werden nicht ausgeliefert; die Regelgruppe `S` meldet dort 57 Stellen (Assertions, Zufallszahlen, ein URL-Aufruf).
11. **Nachtlauf.** Die tägliche Prüfung archivierter SBOMs gegen neue Schwachstellen (Tech-Stack 8.2) und Image-SBOM, Signatur und Provenance (S6) sind nicht umgesetzt.
12. **Bestehende Jobs.** zizmor meldet in den Jobs `web` und `e2e` den Standard-Cache von `setup-node` (Cache Poisoning); beide verwenden `node-version: "22"` ohne feste Unterversion. Die bestehenden Jobs bleiben in diesem Schritt unverändert; die neuen Jobs schalten den Cache aus und pinnen Node.js 22.23.5.
