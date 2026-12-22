# Beta-Release veröffentlichen (GitHub-Pre-Release)

Status: Entwurf für die erste Beta · Stand: 22.12.2026 · Für: Release-Verantwortliche · Gilt für: Beta-Versionen ab `0.1.0-beta.1` · Bezug: [`.github/workflows/release.yml`](../../.github/workflows/release.yml), `scripts/build_release.py`, `scripts/beta_smoke.py`, `docs/beta/`, `CHANGELOG.md`; Engineering-Handbuch 4.1, 9, 12.3 bis 12.5, 14.4, 15.2, 15.4; [Lieferketten-Gate](../infrastructure/lieferketten-gate.md) Abschnitte 9 und 10

Die Beta ist zum Testen mit erfundenen Daten gedacht, nicht für den produktiven Einsatz.

Beispielversion in diesem Runbook: `0.1.0-beta.1` mit dem Tag `v0.1.0-beta.1`. Für eine spätere Beta die Version überall ersetzen.

## 1. Zweck

Dieses Runbook beschreibt, wie aus einem geprüften Commit von `main` eine Beta von Gateway AI als GitHub-Pre-Release entsteht. Testerinnen und Tester laden ein Archiv, installieren nur uv und starten das Gateway mit einem Skript: `starten.sh` auf macOS und Linux, `starten.cmd` auf Windows. Die Webkonsole ist im Archiv schon gebaut; Node.js und OpenSSL braucht es nicht.

Das Paket baut und prüft der Workflow `release` (Abschnitt 3). Den Tag und das Pre-Release legt ein Mensch von Hand an, genau auf dem Commit, den der Workflow geprüft hat, und mit genau den Dateien aus dessen Artefakt. Warum das nicht der Workflow tut, steht in Abschnitt 5.

## 2. Rollen

| Rolle | Aufgabe |
|---|---|
| Release-Verantwortliche (Mensch, Handbuch 4.1) | prüft die Nachweise, setzt den Tag, erstellt das Pre-Release, lädt die Dateien hoch, prüft die Release-Seite und informiert die Testerinnen und Tester |
| Autor des Release-PR (Mensch oder Agent) | setzt Version, Changelog und Release-Notiz im PR. Agenten legen keine Tags und keine Releases an (Handbuch 15.2) |
| Reviewer | unabhängiger Review des Release-PR (Handbuch 9) |
| Freigebende Rollen | gemäss Handbuch 12.4 und 12.5; Freigaben mit Rolle und Datum im Release-Ticket |

## 3. Was der Workflow `release` prüft

Der Workflow [`.github/workflows/release.yml`](../../.github/workflows/release.yml) läuft bei jedem Push auf `main`, bei Pull Requests, die das Paket betreffen (Pfadfilter im Workflow), und von Hand («Run workflow», ohne Eingaben). Er hat fünf Jobs:

| Job (Name des Checks) | Runner | Inhalt |
|---|---|---|
| «release package (build)» | ubuntu-24.04 | baut die Webkonsole (`npm ci`, `npm run build`), erzeugt die SBOMs mit denselben Befehlen wie der Gate-Job «SBOM and licence check», baut das Paket mit `scripts/build_release.py`, prüft `SHA256SUMS` (`sha256sum --check --strict`; dazu muss die Datei jede andere Datei des Pakets nennen, nach Namen sortiert, und sonst nichts), gibt `SHA256SUMS` im Protokoll aus und lädt das Paket als Artefakt `gateway-ai-beta-package` hoch (30 Tage) |
| «release smoke (linux)» | ubuntu-24.04 | lädt das Artefakt und testet das Archiv `tar.gz` mit `scripts/beta_smoke.py` |
| «release smoke (macos)» | macos-15 | dasselbe mit dem Archiv `zip` auf einem Mac mit Apple Silicon |
| «release smoke (macos intel)» | macos-15-intel | dasselbe mit dem Archiv `zip` auf einem Mac mit Intel-Prozessor |
| «release smoke (windows)» | windows-2025 | dasselbe mit dem Archiv `zip` |

Der Smoke-Test prüft das Archiv gegen `SHA256SUMS`, entpackt es, startet es mit dem Startskript des Systems, prüft das laufende Gateway über HTTP, beendet es und startet es erneut. Die Serverausgabe bleibt in einer Protokolldatei auf dem Runner. Kein Smoke-Job lädt etwas hoch: Der erste Start gibt das Admin-Passwort aus.

Das Artefakt enthält genau diese fünf Dateien:

| Datei | Inhalt |
|---|---|
| `gateway-ai-0.1.0-beta.1.zip` | das Paket als ZIP-Archiv, für Windows und macOS |
| `gateway-ai-0.1.0-beta.1.tar.gz` | dasselbe Paket als `tar.gz`, für Linux |
| `gateway-ai-0.1.0-beta.1-python-runtime.cdx.json` | SBOM der Python-Laufzeitabhängigkeiten (CycloneDX) |
| `gateway-ai-0.1.0-beta.1-web.cdx.json` | SBOM der Webkonsole (CycloneDX) |
| `SHA256SUMS` | SHA-256 der vier anderen Dateien im Format von `sha256sum` |

Der Workflow hat nur Leserechte und ist kein Pflicht-Check. Für ein Release muss er trotzdem grün sein, im Release-PR und danach auf `main`.

## 4. Ablauf

### Schritt 1: Release-PR mit Version, Changelog und Release-Notiz

Autor des Release-PR:

1. Branch von `main` anlegen, zum Beispiel `chore/release-0.1.0-beta.1`.
2. Die Version in allen Dateien setzen. Anzeige und Tag verwenden die Form mit Bindestrich (`0.1.0-beta.1`), die Python-Projekte die Form nach PEP 440 (`0.1.0b1`):

   | Datei | Eintrag | Wert |
   |---|---|---|
   | `apps/gateway/src/gateway/version.py` | `PRODUCT_VERSION` | `"0.1.0-beta.1"` |
   | `apps/web/package.json` | `version` | `"0.1.0-beta.1"` |
   | `apps/web/package-lock.json` | `version` des Wurzelpakets (oberste Ebene und unter `packages`, Schlüssel `""`) | `"0.1.0-beta.1"` |
   | `pyproject.toml` im Wurzelverzeichnis und in `apps/gateway`, `packages/privacy`, `packages/inference`, `tools/fake_provider` | `version` | `"0.1.0b1"` |
   | `uv.lock` | Versionen der Workspace-Pakete | mit `uv lock` erzeugen; danach muss `uv sync --locked` durchlaufen |
   | `SECURITY.md` | Abschnitt «Unterstützte Versionen» | eine Zeile für die neue Version mit Datum und dem Hinweis, ob sie Meldungen und Korrekturen erhält |

   Danach mit `git grep` nach der alten Version suchen: Als Produktversion darf sie nirgends mehr stehen. Die Testanleitung (`docs/beta/testanleitung.md`) und die kurze `README.md` im Paket (Quelle `packaging/beta/README.md`, nicht die `README.md` des Repositorys) nennen die Version im Titel. `scripts/build_release.py` liest die Version aus `apps/web/package.json` und lehnt ein abweichendes `--version` ab.
3. `CHANGELOG.md`: den Abschnitt «Unveröffentlicht» in einen Versionsabschnitt `0.1.0-beta.1` mit Datum verschieben, nach Keep a Changelog und mit den bekannten Grenzen (Handbuch 12.3).
4. Release-Notiz `docs/beta/release-notes-0.1.0-beta.1.md` schreiben: was die Beta kann und was nicht, der Start in Kurzform mit Verweis auf `TESTANLEITUNG.md` im Archiv, die Prüfung mit `SHA256SUMS`, Rückmeldungen über die Issue-Vorlage «Beta-Rückmeldung», Sicherheitsprobleme nach `SECURITY.md` und der Satz «Die Beta ist zum Testen mit erfundenen Daten gedacht, nicht für den produktiven Einsatz.» Regeln für den Text: Abschnitt 6.
5. PR mit dem Titel `chore(release): v0.1.0-beta.1` eröffnen (Handbuch 12.5, Punkt 3).

### Schritt 2: PR prüfen

1. Die acht Pflicht-Checks des Workflows `ci` sind grün: «repo hygiene», «python (ruff, mypy, import-linter, pytest)», «web (typecheck, test, build)», «e2e (browser, demo flow)», «secret scan (gitleaks)», «dependency audit (pip-audit, npm audit)», «SBOM and licence check», «SAST (ruff security rules, web rules)».
2. Der Workflow `release` ist grün: «release package (build)», «release smoke (linux)», «release smoke (macos)», «release smoke (macos intel)» und «release smoke (windows)». Er startet im PR nur von selbst, wenn der PR Dateien aus dem Pfadfilter ändert, zum Beispiel unter `docs/beta/`. Sonst von Hand mit «Run workflow» auf dem Branch des PR starten und den Lauf im PR verlinken.
3. Unabhängiger Review (Handbuch 9). Freigaben gemäss Handbuch 12.4 und 12.5 im Release-Ticket festhalten.

### Schritt 3: Merge und Lauf auf `main`

1. Den PR nach `main` mergen.
2. Der Push auf `main` startet den Workflow `release` erneut. Warten, bis alle fünf Jobs grün sind. Auch der Workflow `ci` muss für diesen Commit grün sein. Bis beide fertig sind, nichts weiter nach `main` mergen: Ein neuer Push bricht den laufenden `ci`-Lauf ab und kann einen wartenden `release`-Lauf abbrechen.
3. Den vollen Commit-SHA dieses Laufs (40 Zeichen, im Folgenden `<SHA>`) und die ID des Laufs (`<RUN_ID>`) notieren. Beides steht auf der Seite des Laufs unter «Actions». Mit der GitHub CLI im lokalen Klon (die Platzhalter `{owner}` und `{repo}` füllt `gh` aus dem Remote des Klons):

   ```bash
   gh api "repos/{owner}/{repo}/actions/workflows/release.yml/runs?branch=main&event=push&per_page=5" \
     --jq '.workflow_runs[] | [.id, .head_sha, .status, .conclusion] | @tsv'
   ```

Veröffentlicht wird nur dieser Commit, auch wenn `main` inzwischen weiter ist. Ist der Lauf rot oder abgebrochen (ein wartender Lauf auf `main` wird abgebrochen, wenn ein neuerer Lauf derselben Gruppe kommt), gibt es keinen Tag: Abschnitt 7.

**Bei `0.1.0-beta.1` ist das nicht der Commit des Release-PR.** Nach dem Release-PR folgt vor dem Tag noch ein PR, `fix(web): never deny a sent request, keep the key dialog open`. Er behebt zwei Fehler der Konsole, mit denen es keinen Tag gäbe (Handbuch 12.4, Stufe G1). Er darf direkt nach dem Release-PR nach `main`, ohne auf dessen Läufe zu warten; das Warten aus Nr. 2 gilt für seinen Commit. `<SHA>` ist deshalb der Commit dieses PR auf `main`, `<RUN_ID>` der Lauf für genau diesen Commit, und aus diesem Lauf stammt das Paket. Braucht es nach Abschnitt 7 noch eine Korrektur, gilt deren Commit auf `main`. Wo die Ausnahme in Abschnitt 5 dafür den Merge des Release-PR nennt, gilt stattdessen dieser Absatz. Beide Angaben stehen wie dort vorgesehen als Kommentar im Release-PR, sobald `release` und `ci` für diesen Commit grün sind. Für spätere Versionen gilt dieser Absatz nicht.

### Schritt 4: Artefakt herunterladen

Ohne lokalen Klon zuerst `export GH_REPO=<owner>/<repo>` setzen. Dann füllt `gh` die Platzhalter `{owner}` und `{repo}` in allen Befehlen der Schritte 4 bis 7, und `gh release download` in Schritt 7 findet das Repository ohne `--repo`. In einem neuen Terminal-Fenster müssen `GH_REPO` und die Variable `PAKET` (unten) erneut gesetzt werden, `PAKET` ohne erneutes `mkdir`; wer mit einem Klon arbeitet, wechselt zudem mit `cd` wieder in den Klon.

Das Paket kommt in ein neues, leeres Verzeichnis ausserhalb des Klons, damit nichts davon in git landet:

```bash
PAKET="$HOME/gateway-ai-0.1.0-beta.1"
mkdir "$PAKET"
```

- **Oberfläche:** Seite des Laufs, Abschnitt «Artifacts», `gateway-ai-beta-package` herunterladen und als `$PAKET/artefakt.zip` speichern. GitHub liefert eine ZIP-Datei mit dem Inhalt des Artefakts.
- **REST mit der GitHub CLI** (im Klon oder mit `GH_REPO`):

  ```bash
  gh api "repos/{owner}/{repo}/actions/runs/<RUN_ID>/artifacts" \
    --jq '.artifacts[] | [.id, .name, .expired] | @tsv'
  gh api "repos/{owner}/{repo}/actions/artifacts/<ARTIFACT_ID>/zip" > "$PAKET/artefakt.zip"
  ```

Dann entpacken und den Inhalt ansehen:

```bash
unzip -q "$PAKET/artefakt.zip" -d "$PAKET/dateien"
ls -1 "$PAKET/dateien"
```

`ls -1` muss genau die fünf Dateien aus Abschnitt 3 zeigen. Das Artefakt bleibt 30 Tage erhalten.

### Schritt 5: Prüfsummen lokal prüfen

Unter Linux:

```bash
(cd "$PAKET/dateien" && sha256sum --check --strict SHA256SUMS)
```

Unter macOS:

```bash
(cd "$PAKET/dateien" && shasum -a 256 --check SHA256SUMS)
```

Alle vier Dateien müssen «OK» melden. Die Klammern lassen die Shell im Klon, wo Schritt 6 weitergeht. Unter Windows in PowerShell `Get-FileHash -Algorithm SHA256 <Datei>` für jede Datei mit `SHA256SUMS` vergleichen (Gross- und Kleinschreibung der Hex-Zeichen spielt keine Rolle). Zusätzlich `SHA256SUMS` mit der Ausgabe des Schritts «Verify the checksums of the package» im Protokoll des Jobs «release package (build)» vergleichen: Die Werte müssen gleich sein. Weicht etwas ab: nicht veröffentlichen (Abschnitt 7).

### Schritt 6: Tag setzen und Pre-Release erstellen

Erst jetzt, und nur wenn die Schritte 3 bis 5 ohne Befund sind. Hochgeladen werden genau die fünf Dateien aus dem Artefakt: keine weitere Datei, kein Protokoll und kein lokal neu gebautes Paket.

**1. Zuerst den annotierten Tag setzen und prüfen.** Der Tag muss annotiert sein (Handbuch 12.3; Abschnitt 8, Punkt 1) und genau auf `<SHA>` zeigen. Gibt es den Tag beim Veröffentlichen noch nicht, legt GitHub nur einen einfachen (nicht annotierten) Tag an, und der lässt sich danach nicht mehr ersetzen (Abschnitt 6, Punkt 1). Deshalb setzt die Release-Verantwortliche den Tag vor dem Pre-Release, im Klon:

```bash
git fetch origin main
git tag -a v0.1.0-beta.1 <SHA> -m "Gateway AI 0.1.0-beta.1 (Beta)"
git cat-file -t v0.1.0-beta.1
git rev-parse 'v0.1.0-beta.1^{commit}'
```

Die erste Prüfung muss `tag` ausgeben (ein annotierter Tag), die zweite `<SHA>`. Gibt eine der beiden etwas anderes aus, den lokalen Tag mit `git tag -d v0.1.0-beta.1` löschen und neu setzen. Erst dann pushen. Der Befehl prüft den Tag noch einmal und pusht nur, wenn beides stimmt:

```bash
test "$(git cat-file -t v0.1.0-beta.1)" = tag &&
  test "$(git rev-parse 'v0.1.0-beta.1^{commit}')" = "<SHA>" &&
  git push origin v0.1.0-beta.1
```

Neu gepusht ist der Tag, wenn `git push` «[new tag]» meldet; «Everything up-to-date» heisst, dass genau dieser Tag schon auf GitHub liegt. Gibt der Befehl nichts oder nur einen Fehler aus, hat er nichts gepusht. Ob der Tag auf GitHub liegt und stimmt, zeigen die beiden Tag-Abfragen aus Variante B, Schritt 3 (`tag` und `<SHA>`). Ein gepushter Tag wird nie verschoben oder gelöscht.

Ohne lokalen Klon geht dasselbe über REST, mit `GH_REPO` wie zu Beginn von Schritt 4 (sonst füllt `gh` die Platzhalter `{owner}` und `{repo}` nur im Klon): zuerst das Tag-Objekt, dann die Referenz darauf. Die Referenz entsteht nur, wenn das neue Tag-Objekt `v0.1.0-beta.1` heisst und auf `<SHA>` zeigt. Ihre Antwort muss `tag` lauten (ein annotierter Tag), nicht `commit`, und die letzte Abfrage muss `<SHA>` ausgeben:

```bash
TAG_OBJEKT=$(gh api --method POST "repos/{owner}/{repo}/git/tags" \
  -f tag=v0.1.0-beta.1 -f object=<SHA> -f type=commit \
  -f message="Gateway AI 0.1.0-beta.1 (Beta)" \
  -f 'tagger[name]=<Rolle>' -f 'tagger[email]=<Adresse>' --jq '.sha')
test "$(gh api "repos/{owner}/{repo}/git/tags/$TAG_OBJEKT" \
    --jq '.tag + " " + .object.type + " " + .object.sha')" = "v0.1.0-beta.1 commit <SHA>" &&
  gh api --method POST "repos/{owner}/{repo}/git/refs" \
    -f ref=refs/tags/v0.1.0-beta.1 -f sha="$TAG_OBJEKT" --jq '.object.type'
gh api "repos/{owner}/{repo}/commits/v0.1.0-beta.1" --jq '.sha'
```

Gibt der mittlere Befehl nicht `tag` aus, sondern nichts oder einen Fehler: nicht weitermachen. Ob der Tag trotzdem auf GitHub liegt und stimmt, zeigen die beiden Tag-Abfragen aus Variante B, Schritt 3 (`tag` und `<SHA>`); die Referenz kann bestehen, auch wenn die Antwort auf ihr Anlegen verloren ging. Ein Tag-Objekt ohne Referenz ist kein Tag; es bleibt unsichtbar und stört nicht.

**2. Release-Text aus dem geprüften Commit holen.** Der Text stammt so aus demselben Commit wie das Paket, unabhängig davon, welcher Branch im Klon ausgecheckt ist und ob dort Änderungen liegen. Im Klon:

```bash
git show <SHA>:docs/beta/release-notes-0.1.0-beta.1.md > "$PAKET/release-notes.md"
```

Ohne Klon, mit `GH_REPO`:

```bash
gh api "repos/{owner}/{repo}/contents/docs/beta/release-notes-0.1.0-beta.1.md?ref=<SHA>" \
  -H "Accept: application/vnd.github.raw" > "$PAKET/release-notes.md"
```

Danach muss `head -n 1 "$PAKET/release-notes.md"` genau `# Gateway AI 0.1.0-beta.1` ausgeben. Sonst ist die Datei nicht der Release-Text (zum Beispiel leer oder eine Fehlermeldung von GitHub); dann nicht weitermachen.

**3. Pre-Release erstellen**, mit einer der beiden Varianten.

**Variante A: Oberfläche**

1. Im Repository «Releases», dann «Draft a new release».
2. Bei «Choose a tag» den bestehenden Tag `v0.1.0-beta.1` auswählen.
3. Titel `Gateway AI 0.1.0-beta.1 (Beta)`; als Text den Inhalt von `$PAKET/release-notes.md` einfügen.
4. Die fünf Dateien aus `$PAKET/dateien` in das Feld für Anhänge ziehen.
5. «Set as a pre-release» ankreuzen.
6. Zuerst «Save draft» und den Entwurf prüfen (Tag, Titel, Text, Pre-Release, fünf Dateien). Dann den Tag auf GitHub prüfen wie in Variante B, Schritt 3 (`tag` und `<SHA>`), und erst danach «Publish release».

**Variante B: REST mit der GitHub CLI** (im Klon oder mit `GH_REPO`; `<owner>`, `<repo>` und `<RELEASE_ID>` aus den Antworten übernehmen)

1. Entwurf zum bestehenden Tag anlegen. Ein Entwurf ist für andere nicht sichtbar:

   ```bash
   gh api --method POST "repos/{owner}/{repo}/releases" \
     -f tag_name=v0.1.0-beta.1 \
     -f name="Gateway AI 0.1.0-beta.1 (Beta)" \
     -F body=@"$PAKET/release-notes.md" \
     -F prerelease=true -F draft=true \
     --jq '.id, .upload_url'
   ```

2. Jede der fünf Dateien an die Upload-Adresse des Releases hochladen (`upload_url` aus der Antwort ohne den Zusatz `{?name,label}`):

   ```bash
   UPLOAD_URL="https://uploads.github.com/repos/<owner>/<repo>/releases/<RELEASE_ID>/assets"
   for file in "$PAKET"/dateien/*; do
     gh api --method POST "$UPLOAD_URL?name=$(basename "$file")" \
       -H "Content-Type: application/octet-stream" --input "$file" --jq '.name'
   done
   ```

3. Entwurf und Tag prüfen. Der Tag muss auf GitHub annotiert sein und auf `<SHA>` zeigen; fehlt er dort, legt GitHub beim Veröffentlichen einen einfachen Tag an (Teil 1):

   ```bash
   gh api "repos/{owner}/{repo}/releases/<RELEASE_ID>" \
     --jq '.draft, .prerelease, .tag_name, .name, (.body // "" | split("\n") | .[0]), [.assets[].name]'
   gh api "repos/{owner}/{repo}/git/ref/tags/v0.1.0-beta.1" --jq '.object.type'
   gh api "repos/{owner}/{repo}/commits/v0.1.0-beta.1" --jq '.sha'
   ```

   Die erste Abfrage zeigt nach dem Titel die erste Zeile des Release-Texts; sie muss `# Gateway AI 0.1.0-beta.1` lauten. Die zweite Abfrage muss `tag` ausgeben, die dritte `<SHA>`.

4. Nur wenn die beiden Tag-Prüfungen `tag` und `<SHA>` ausgeben, veröffentlichen; sonst nicht veröffentlichen (Abschnitt 7). Der Befehl prüft den Tag noch einmal und veröffentlicht nur, wenn beides stimmt:

   ```bash
   test "$(gh api "repos/{owner}/{repo}/git/ref/tags/v0.1.0-beta.1" --jq '.object.type')" = tag &&
     test "$(gh api "repos/{owner}/{repo}/commits/v0.1.0-beta.1" --jq '.sha')" = "<SHA>" &&
     gh api --method PATCH "repos/{owner}/{repo}/releases/<RELEASE_ID>" -F draft=false --jq '.html_url'
   ```

   Gibt der Befehl keine Adresse der Release-Seite aus, im Browser unter «Releases» nachsehen. Steht beim Release «Pre-release» und nicht mehr «Draft», ist es trotzdem veröffentlicht (zum Beispiel, weil die Antwort von GitHub verloren ging): weiter mit Schritt 7. Steht dort noch «Draft», ist nichts veröffentlicht: die beiden Tag-Abfragen aus Schritt 3 einzeln ausführen; stimmen sie, den Befehl wiederholen, sonst Abschnitt 7.

### Schritt 7: Release-Seite und Downloads prüfen

1. Die Release-Seite zeigt «Pre-release», den Tag `v0.1.0-beta.1` und genau die fünf Dateien.
2. Der Tag ist annotiert und zeigt auf den geprüften Commit:

   ```bash
   gh api "repos/{owner}/{repo}/git/ref/tags/v0.1.0-beta.1" --jq '.object.type'
   gh api "repos/{owner}/{repo}/commits/v0.1.0-beta.1" --jq '.sha'
   ```

   Die erste Abfrage muss `tag` ausgeben, die zweite `<SHA>`.

3. Die fünf Dateien von der Release-Seite in ein neues, leeres Verzeichnis laden (im Browser oder mit `gh release download v0.1.0-beta.1 --dir <leeres Verzeichnis>`) und dort die Prüfung aus Schritt 5 wiederholen. Alle vier Dateien müssen «OK» melden, und `SHA256SUMS` muss mit der Datei aus dem Artefakt übereinstimmen (`cmp`).

### Schritt 8: Testerinnen und Tester informieren

Die Release-Verantwortliche schreibt den Testerinnen und Testern:

- den Link zur Release-Seite und welches Archiv für welches System gedacht ist (`zip` für Windows und macOS, `tar.gz` für Linux);
- wie sie die Datei mit `SHA256SUMS` prüfen (Testanleitung, Abschnitt 2);
- dass sie nur uv installieren und dann nach `LIESMICH.txt` und `TESTANLEITUNG.md` im Archiv starten;
- dass sie nur erfundene Testdaten verwenden und in Rückmeldungen nie Passwörter, API-Schlüssel oder echte Personendaten einfügen;
- dass Rückmeldungen über die Issue-Vorlage «Beta-Rückmeldung» gehen und Sicherheitsprobleme nicht ins Formular, sondern nach `SECURITY.md` (in öffentlichen Issues nie technische Details);
- den Satz «Die Beta ist zum Testen mit erfundenen Daten gedacht, nicht für den produktiven Einsatz.»

Für diese Nachricht gelten dieselben Regeln wie für den Release-Text (Abschnitt 6). Namen und Kontaktdaten der Testerinnen und Tester gehören nicht ins Repository.

## 5. Warum Tag und Release von Hand entstehen

Jeder Workflow läuft mit einem Token, das nur den Inhalt des Repositorys lesen darf: `permissions: contents: read` auf oberster Ebene und keine Rechte auf Job-Ebene. Ein Unit-Test verlangt das für jede Workflow-Datei (`tests/unit/supply_chain/test_gate_workflow.py`; Lieferketten-Gate Abschnitt 10, Punkt 1), und `tests/unit/supply_chain/test_release_workflow.py` hält den Workflow `release` zusätzlich fest. Um ein Release anzulegen, bräuchte der Workflow `contents: write`. Ein solches Token könnte auch Tags setzen oder verschieben und auf jeden Branch pushen, den kein Branch-Schutz sperrt.

Mehr Rechte für einen Workflow sind eine Lockerung (Handbuch 15.4; Lieferketten-Gate Abschnitt 9): eigener PR mit Label `review:security`, Begründung, Ticket, Security-Review und Freigabe durch zwei Menschen. Zudem setzen nach Handbuch 12.3 nur Menschen Tags, und Agenten erstellen weder Tags noch Releases (Handbuch 15.2). Deshalb baut und prüft der Workflow das Paket, und ein Mensch veröffentlicht es. **Welcher Commit bei `0.1.0-beta.1` den Tag erhält und aus welchem Lauf das Paket stammt, steht am Ende von Schritt 3, nicht in der folgenden Ausnahme.**

**Ausnahme für `0.1.0-beta.1`.** Der Owner hat am 17.12.2026 angewiesen, diese Beta als GitHub-Pre-Release zu veröffentlichen, und am 22.12.2026 entschieden, dass die geprüften Korrekturen seit dem 17.12.2026 vor dem Tag nach `main` kommen. Das Paket stammt deshalb aus dem Lauf nach dem Merge des Release-PR, nicht aus einem früheren. Die Freigabe liegt damit beim Owner (Handbuch 4.1, letzter Absatz). Der Agent in der Rolle Integrator führt die Schritte 3 bis 7 im Auftrag des Owners aus, mit dem annotierten Tag aus Schritt 6, und hält den geprüften Commit und den Lauf im Release-PR fest. Kann der Agent keinen Tag setzen (am 20.12.2026 lehnte GitHub seinen Push ab), setzt der Owner den annotierten Tag selbst (Schritt 6, Teil 1). Danach erstellt der Agent das Pre-Release und prüft es (übriger Schritt 6 und Schritt 7). Lehnt GitHub auch das ab, führt der Owner die Schritte 4 bis 7 selbst aus. `<SHA>` ist dabei der Merge-Commit des Release-PR und `<RUN_ID>` der Lauf des Workflows `release` auf `main` für genau diesen Commit; beide stehen, sobald `release` und `ci` für diesen Commit grün sind, als Kommentar im Release-PR (`chore(release): v0.1.0-beta.1`). Bricht beim Owner etwas ab, gilt der Rat des Hilfsskripts, das der Integrator dem Owner dafür gibt (es liegt nicht im Repository). Zum Löschen rät es höchstens bei einem Entwurf, den es selbst als falsch meldet, nie bei einem Tag, einem veröffentlichten Release oder einer Datei darin. Hilft der Rat nicht weiter, geht die Ausgabe an den Integrator. Bricht der Agent in seinem Teil ab, löscht er höchstens einen eigenen Entwurf, den sein Skript als falsch meldet; am Tag und am veröffentlichten Release ändert er nichts und gibt die Ausgabe dem Owner. In beiden Fällen entscheiden Owner und Integrator gemeinsam, wie es nach Abschnitt 7 weitergeht. Für spätere Versionen gilt wieder der Ablauf oben, solange der Owner nichts anderes festlegt.

## 6. Regeln

1. **Tag erst nach grünem Lauf.** Der Tag entsteht erst, wenn der Workflow `release` auf `main` für genau diesen Commit grün ist, und er zeigt auf diesen Commit. Welcher Commit das bei `0.1.0-beta.1` ist, steht am Ende von Schritt 3. Tags werden nie verschoben oder gelöscht (Handbuch 12.3). Ein Fehler nach der Veröffentlichung führt zu einer neuen Version (zum Beispiel `0.1.0-beta.2`), nie zu einem verschobenen Tag.
2. **Nur die geprüften Dateien.** Hochgeladen werden die fünf Dateien aus dem Artefakt des geprüften Laufs, unverändert. Kein lokal gebautes Paket und keine Protokolle als Release-Dateien: Protokolle der Smoke-Tests und die Ausgabe eines ersten Starts enthalten das Admin-Passwort. Sie gehören weder ins Release noch in Issues.
3. **Release-Text ohne Werbeaussagen.** Keine Aussagen wie «100% anonym», «DSGVO-zertifiziert» oder «alle KI-Nutzung geschützt» und keine Zertifizierungen (Handbuch 11, `docs/ux/texte/schreibregeln.md`). Die Grenzen der Erkennung gehören in den Text.
4. **Nur erfundene Daten.** Beispiele, Bildschirmfotos und Texte des Releases enthalten nur erfundene Daten: keine echten Namen, keine E-Mail-Adressen ausserhalb reservierter Testdomains, keine Schlüssel und keine Passwörter.
5. **Keine Lizenz für Gateway AI.** Das Release enthält keine Lizenzdatei für Gateway AI. Erlaubt ist nur, was im Paket steht (`packaging/beta/README.md`): die Beta `0.1.0-beta.1` herunterladen und auf eigenen Rechnern mit erfundenen Daten testen (Entscheid des Owners vom 22.12.2026, nur für diese Version; für jede weitere Beta entscheidet der Owner neu). Die Lizenztexte der Drittsoftware in der Konsole gehören dagegen dazu (`apps/web/dist/THIRD_PARTY_NOTICES.md`); ohne diese Datei baut `scripts/build_release.py` kein Paket. Es gilt der Vermerk aus `README.md`: «Alle Rechte vorbehalten», der Lizenzentscheid ist ausstehend.

## 7. Wenn etwas schiefgeht

| Lage | Vorgehen |
|---|---|
| Workflow `release` oder `ci` rot oder abgebrochen | kein Tag. Fehler über einen normalen PR beheben oder den Lauf wiederholen («Re-run all jobs»), dann weiter mit Schritt 3 |
| Ein macOS-Job bekommt keinen Runner und wird nach 15 Minuten abgebrochen (Meldung «The job was not acquired by Runner of type hosted even after multiple attempts») | kein Tag. Bei GitHub war kein Runner frei; über das Paket sagt das nichts aus. Den Lauf später wiederholen, bis alle fünf Jobs grün sind |
| Artefakt abgelaufen (nach 30 Tagen) | den Lauf des Commits wiederholen. Das neue Artefakt stammt vom selben Commit und ist wieder von den Smoke-Jobs geprüft; Archive und Prüfsummen können sich vom früheren Artefakt unterscheiden. Weiter mit Schritt 4 |
| Prüfsumme stimmt vor der Veröffentlichung nicht (Schritt 5) | nicht veröffentlichen. Artefakt neu laden; bleibt die Abweichung, Lauf wiederholen und den Security Engineer informieren |
| Tag fehlt auf GitHub (Schritt 6; die Abfragen melden `Not Found (HTTP 404)` oder `No commit found`) | nicht veröffentlichen. Den lokalen Tag prüfen wie in Schritt 6, Teil 1, nur falls er fehlt oder nicht stimmt, neu setzen, dann mit dem abgesicherten Befehl pushen und die Prüfungen wiederholen |
| Tag auf GitHub nicht annotiert (Ausgabe `commit`) | nicht veröffentlichen und den Tag nicht löschen. Owner informieren; der Owner entscheidet, ob die Beta mit diesem Tag oder als neue Version erscheint |
| Prüfsumme stimmt nach der Veröffentlichung nicht (Schritt 7) | Testerinnen und Tester noch nicht informieren. Die abweichende Datei im Release löschen, die Datei aus dem Artefakt neu hochladen und Schritt 7 wiederholen. Bleibt die Abweichung, Security Engineer informieren und im Release-Text davor warnen; der Tag bleibt |
| Fehler in einer veröffentlichten Beta | Tag und Release bleiben. Neue Beta-Version über einen neuen Release-PR; das fehlerhafte Release im Text als zurückgezogen kennzeichnen und im Changelog vermerken (Handbuch 12.3) |
| Tag auf einem falschen Commit | nicht verschieben und nicht löschen. Release im Text als zurückgezogen kennzeichnen und eine neue Version vom geprüften Commit veröffentlichen |
| Passwort, Schlüssel oder echte Daten in einem Release oder einem Issue | Handbuch 14.4: als kompromittiert behandeln, Stelle bereinigen. Hat eine Testerin oder ein Tester das eigene Admin-Passwort eingefügt: Text entfernen und die Person bitten, das Passwort zu ersetzen |

## 8. Offene Punkte

1. **Annotierter Tag (entschieden am 17.12.2026).** Handbuch 12.3 sieht annotierte Tags vor, GitHub legt beim Veröffentlichen nur einen einfachen Tag an. Auch Betas erhalten deshalb einen annotierten Tag, vorab gesetzt wie in Schritt 6, Teil 1 («Zuerst den annotierten Tag setzen und prüfen») beschrieben.
2. **Schutz der Tags `v*`.** Ein Tag-Ruleset, das Verschieben und Löschen sperrt, fehlt (Handbuch 16, PROC-02). Bis dahin gilt die Regel organisatorisch.
3. **Herkunftsnachweis.** Die Pakete sind nicht signiert, und es gibt keine Provenance-Attestierung (Stufe S6, Lieferketten-Gate Abschnitt 10, Punkt 11). `SHA256SUMS` liegt neben den Archiven auf derselben Release-Seite: Die Datei deckt Übertragungsfehler auf, aber kein verändertes Release. Eine Attestierung aus dem Workflow bräuchte zusätzliche Rechte (`id-token: write`, `attestations: write`) und wäre eine Lockerung (Abschnitt 5).
4. **Kein Pflicht-Check.** Ein PR, der das Paket bricht, lässt sich trotz rotem Workflow `release` mergen; nur der Release-PR verlangt ihn (Schritt 2). Ob die fünf Jobs Pflicht-Checks werden, entscheidet der Owner mit dem Branch-Schutz (Lieferketten-Gate Abschnitt 10, Punkt 1).
5. **Systeme der Smoke-Jobs.** Die Smoke-Jobs laufen auf Ubuntu 24.04, auf Windows Server 2025 und auf macOS 15, einmal mit Apple Silicon und einmal mit Intel-Prozessor. Die beiden macOS-Jobs haben dieselbe macOS-Version und dieselben Schritte, laufen aber auf verschiedenen Runnern mit je eigenem Image; Prozessor, Zahl der Kerne und Arbeitsspeicher unterscheiden sich ([GitHub-Doku zu den Runnern](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)). Das Archiv `tar.gz` startet nur der Linux-Job. Andere macOS-Versionen als 15 (ältere wie neuere), andere Linux-Systeme als Ubuntu 24.04 auf x86_64, Windows 10 und Windows 11 prüfen erst die Testerinnen und Tester.
6. **Ende des Images von macOS 15.** GitHub nimmt das Image von macOS 15 im Herbst 2027 aus dem Betrieb und will Intel auf macOS danach nicht mehr unterstützen ([GitHub-Changelog vom 19.09.2025](https://github.blog/changelog/2025-09-19-github-actions-macos-13-runner-image-is-closing-down/)). Seit dem 26.02.2026 ist auch `macos-26-intel` allgemein verfügbar ([GitHub-Changelog vom 26.02.2026](https://github.blog/changelog/2026-02-26-macos-26-is-now-generally-available-for-github-hosted-runners/)); dieser Changelog nennt kein Ende für das Image und nimmt die frühere Ankündigung nicht zurück. Vor dem Herbst 2027 muss der Job «release smoke (macos)» auf ein neueres Image wechseln, etwa `macos-26`. Der Job «release smoke (macos intel)» entfällt spätestens, wenn GitHub Intel auf macOS nicht mehr anbietet. Ob er bis dahin auf `macos-26-intel` wechselt, um auch macOS 26 mit Intel-Prozessor zu prüfen, entscheidet der Owner. Den Job zu entfernen ist eine Lockerung (Handbuch 15.4): eigener PR mit Label `review:security`, Begründung, Ticket, Security-Review und Freigabe durch zwei Menschen. Ist er nach Punkt 4 Pflicht-Check geworden, gilt dasselbe für das Austragen aus dem Branch-Schutz, über ein Ticket und mit einer lesenden Abfrage danach.
