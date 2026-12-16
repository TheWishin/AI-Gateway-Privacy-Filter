# Abhängigkeitsrichtlinie und Lizenz-Erlaubnisliste

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Stack-Vorschlag («Gepinnte Versionen nach Kompatibilitäts- und Lizenzcheck»), §04 Supply Chain, §08 Varianten A/B und CI/CD, §12 Lieferobjekt «Liste aller Libraries/Modelle»; SEC-01; SUP-01, SUP-03, SUP-06, LIC-01

> Technischer Entwurf, **keine Rechtsberatung**. Alle Lizenzeinstufungen: **rechtliche Prüfung erforderlich** vor dem ersten Pilot und vor der ersten Auslieferung an Kunden (LIC-03). Abrufdatum aller Quellen: 14.12.2026 (UTC).

## 1. Zweck und Abgrenzung

Diese Richtlinie macht die Regeln aus [`docs/architecture/tech-stack-und-lizenzen.md`](../../../architecture/tech-stack-und-lizenzen.md) (im Folgenden **TSL**) verbindlich und prüfbar. Sie wiederholt dort Belegtes nicht:

| Thema | Steht in | Diese Richtlinie ergänzt |
|---|---|---|
| Komponentenliste mit Version, Lizenz, Securitystatus (Lieferobjekt §12) | TSL §4 | Aufnahmekriterien für jeden neuen Eintrag (Abschnitt 4) |
| Lizenzfamilien A/B/C/X, erste Allow-/Denylist | TSL §6 | SPDX-genaue Erlaubnisliste, getrennt SaaS / On-Prem / Werkzeug (Abschnitt 3) |
| Lockfile, Cooldown, Update-Kadenz, CVE-Fristen | TSL §8.1, §8.4, §8.5 | Regeln zu privaten Indizes, Namensverwechslung, Lockfile-Review (Abschnitt 5) |
| Review-Pflicht für Abhängigkeiten | Engineering-Handbuch §9 (Prüfrolle Supply-Chain/Lizenz-Analyst), §15 | Ausnahmeprozess mit Befristung und Nachweisort (Abschnitt 7) |

Nicht Gegenstand: Lizenzen und Herkunft von Modellgewichten (eigenes Arbeitspaket dieses Teilbereichs; TSL §4.6), Basis-Images, Signatur und SBOM-Format (TSL §8.2–8.3).

**Geltung für Demo D1 (Charter §13):** Die mit «D1» markierten Regeln gelten bereits für die Demo-Umsetzung. Alle übrigen gelten ab MVP-Sprint S1.

## 2. Begriffe

| Begriff | Bedeutung |
|---|---|
| Laufzeitabhängigkeit | Paket, das im Gateway-Image oder im gebauten Web-Bundle landet (Python `dependencies`, npm `dependencies`, alles transitiv Nachgezogene) |
| Werkzeug | Paket, das nur in Entwicklung, Test oder CI läuft und nie ausgeliefert wird (Python-Gruppe `dev`, npm `devDependencies`, CI-Binaries) |
| SaaS (Variante A) | LeLu betreibt die Software; Kunden erhalten keine Kopie |
| Auslieferung (Variante B, On-Prem) | Jede Weitergabe einer Kopie an Dritte: Container-Images, Offline-Bundles, Web-Bundles, **auch öffentlich abrufbare Images und Demo-Bundles für Design-Partner** |
| SPDX-Ausdruck | Lizenzangabe nach SPDX License List (geprüft gegen Listenstand vom 25.11.2026, Quelle Q1) |

**Regel R-00 (D1):** Ein Artefakt, das dieselben Pakete für SaaS und On-Prem enthält, wird nach der strengeren Spalte (On-Prem) bewertet. Annahme: Der MVP baut ein einziges Gateway-Image für beide Varianten (Master v0.2 §08).

## 3. Lizenz-Erlaubnisliste (SPDX)

Klassen: **E** erlaubt · **EA** erlaubt mit Auflage · **ED** nur nach Einzelentscheid (Abschnitt 7) · **V** verboten. Zuordnung zu TSL §6: A ≙ E/EA, B ≙ EA/ED, C ≙ Werkzeugspalte, X ≙ V.

Für **jede** Auslieferung gilt zusätzlich Auflage **N**: Copyright- und Lizenztext in `THIRD_PARTY_NOTICES` (LIC-02).

| SPDX-Kennung | SaaS | On-Prem | Werkzeug | Auflage | Begründung |
|---|---|---|---|---|---|
| `MIT`, `MIT-0`, `ISC`, `0BSD`, `BSD-2-Clause`, `BSD-3-Clause`, `Zlib`, `BSL-1.0`, `BlueOak-1.0.0` | E | E | E | N | Permissiv, keine Quelltextpflicht. `BSL-1.0` ist die Boost-Lizenz, nicht zu verwechseln mit `BUSL-1.1` |
| `Apache-2.0` | E | EA | E | N plus `NOTICE`-Dateien unverändert mitliefern; Änderungen kennzeichnen | Permissiv mit Patentlizenz; NOTICE-Pflicht bei Weitergabe |
| `Python-2.0`, `PSF-2.0` | E | E | E | N | Permissiv; PyPI-Pakete nutzen beide Kennungen |
| `PostgreSQL`, `Unicode-3.0` | E | E | E | N | Permissiv |
| `Unlicense`, `CC0-1.0` | E | E | E | keine | Gemeinfreiheitserklärung; Wirksamkeit in CH nicht abschliessend geklärt (rechtliche Prüfung erforderlich), Risiko gering |
| `CC-BY-4.0` | EA | EA | E | Namensnennung in `THIRD_PARTY_NOTICES` | Nur für Daten, Listen, Dokumentation; **nicht für Code** (für Code: ED) |
| `MPL-2.0` | EA | EA | E | MPL-Dateien unverändert lassen; bei Änderung Quelltext dieser Dateien bereitstellen | Datei-bezogenes Copyleft (TSL §6) |
| `MPL-2.0-no-copyleft-exception`, `EPL-2.0`, `CDDL-1.0`, `EUPL-1.2`, `Artistic-2.0`, `OFL-1.1` | ED | ED | E | je nach Entscheid | Copyleft- oder Sonderbedingungen mit unterschiedlicher Reichweite; Hausstil verlangt ohnehin Systemschrift (keine gebündelten Fonts) |
| `LGPL-2.1-only`, `LGPL-2.1-or-later`, `LGPL-3.0-only`, `LGPL-3.0-or-later` | EA | ED | E | Austauschbarkeit der Bibliothek, Lizenztext, kein vertragliches Verbot von Reverse Engineering zur Fehlersuche | TSL D-STK-05: im Auslieferungsumfang vermeiden (asyncpg statt psycopg, python-stdnum nur als Test-Orakel) |
| `GPL-2.0-only WITH Classpath-exception-2.0`, `GPL-3.0-or-later WITH GCC-exception-3.1`, `Apache-2.0 WITH LLVM-exception` | ED | ED | E | – | Ausnahmeklauseln ändern die Reichweite; `LLVM-exception` erweitert nur Apache-2.0 und ist voraussichtlich unkritisch (Annahme) |
| `GPL-2.0-only`, `GPL-2.0-or-later`, `GPL-3.0-only`, `GPL-3.0-or-later` | V | V | EA | Unverändert, nicht im Image, nicht im Bundle | Starkes Copyleft bei Weitergabe; SaaS ebenfalls V wegen R-00 |
| `AGPL-3.0-only`, `AGPL-3.0-or-later` | V | V | EA | Unverändert und intern betrieben (z. B. Renovate, TruffleHog laut TSL §4.7) | Netzwerkklausel trifft auch den SaaS-Betrieb |
| `SSPL-1.0`, `BUSL-1.1`, `Elastic-2.0`, `LicenseRef-RSALv2`, `LicenseRef-Commons-Clause` | V | V | ED | – | Nutzungsbeschränkung für Dienste oder Konkurrenzangebote (Redis ≥ 8, Terraform ≥ 1.6, TSL §6). RSALv2 und Commons Clause sind nicht in der SPDX-Liste (Q1), daher `LicenseRef-` |
| `CC-BY-NC-*`, `CC-BY-ND-*`, `CC-BY-NC-SA-*`, `CC-BY-NC-ND-*` | V | V | V | – | Keine kommerzielle Nutzung bzw. keine Bearbeitung |
| `CC-BY-SA-4.0` (Daten), `LicenseRef-LGPL-LR` (Sprachressourcen) | ED | ED | E | Share-alike bei Weitergabe | Für Code V. `LGPL-LR` steht nicht in der SPDX-Liste (Q1); TSL §4.6 führt es ohne Präfix |
| `WTFPL`, eigene `LicenseRef-*` mit bekanntem Text | ED | ED | ED | – | Unübliche Texte, Einzelprüfung |
| Fehlend, `NOASSERTION`, `UNKNOWN`, `SEE LICENSE IN …` ohne geprüften Text | V | V | ED | – | Ohne Lizenz kein Nutzungsrecht; blockiert bis geklärt |

### 3.1 Auswertungsregeln für Lizenzausdrücke

1. **L-01 (D1):** `A OR B` ist zulässig, wenn mindestens eine Option zulässig ist; die gewählte Option wird in der SBOM bzw. im Ausnahmeregister vermerkt.
2. **L-02 (D1):** `A AND B` ist nur zulässig, wenn **jeder** Teil zulässig ist; die strengste Klasse gilt.
3. **L-03:** Massgeblich ist die Lizenz der **konkreten Version** im Lockfile. Ändert ein Update die Lizenz, blockiert das Gate wie bei einer Neuaufnahme.
4. **L-04:** Weichen Metadaten und `LICENSE`-Datei voneinander ab, gilt die strengere Angabe bis zur Klärung.
5. **L-05:** Freitext-Angaben (z. B. «MIT License» aus Trove-Klassifikatoren) werden über eine versionierte Abbildungstabelle auf SPDX normalisiert; nicht abbildbare Werte gelten als «fehlend».
6. **L-06:** Werkzeuge und Laufzeit werden getrennt geprüft (eigene Dependency-Gruppen, TSL §6). Ein Werkzeug, das ins Image gelangt, wird als Laufzeitabhängigkeit bewertet.

## 4. Aufnahmekriterien für ein neues Paket

Gilt für jede neue direkte Abhängigkeit (Python oder npm) und für jede neue transitive Laufzeitabhängigkeit, die ein Lockfile-Diff zeigt. Der Nachweis steht in der PR-Beschreibung (Vorlage Abschnitt 4.2) und danach in TSL §4.

| Nr. | Kriterium | Prüfung | Messgrösse |
|---|---|---|---|
| A-01 (D1) | **Notwendigkeit** | Standardbibliothek oder vorhandenes Paket genügt nicht | Begründung in einem Satz; Eigencode unter rund 50 Zeilen wird selbst geschrieben (Annahme) |
| A-02 (D1) | **Lizenz** | SPDX-Ausdruck aus Registry-Metadaten und `LICENSE`-Datei | Klasse gemäss Abschnitt 3 für die betroffene Spalte |
| A-03 | **Pflege** | Registry-Historie, deps.dev | Stabiles Release in den letzten 12 Monaten **oder** begründet ausgereift (TSL nutzt R12); mehr als ein Maintainer bevorzugt |
| A-04 (D1) | **Herkunft** | Registry-Seite, verlinktes Quell-Repository, Release-Tag, Provenance-Attestierung (PyPI, npm) wo vorhanden | Quell-Repository verlinkt und Version dort getaggt; Attestierung ist Pluspunkt, kein Freibrief (LiteLLM-Fall, TSL §8.3) |
| A-05 (D1) | **Name und Identität** | Schreibweise gegen das gemeinte Projekt prüfen, Erstveröffentlichung, Vorgängernamen | Paket existiert seit mindestens 90 Tagen (Annahme); keine Namensähnlichkeit zu einem populäreren Paket ohne Erklärung |
| A-06 | **Transitive Tiefe** | Lockfile-Diff | Neue transitive Laufzeitpakete: bis 10 normal, 11–25 Einzelentscheid, über 25 Ablehnung (Schwellen sind Annahme) |
| A-07 (D1) | **Telemetrie und Netzverkehr** | Doku, Quelltext-Stichprobe, Canary-Test T19 | Kein Netzzugriff beim Import oder ohne expliziten Aufruf; Telemetrie standardmässig aktiv ist für Laufzeit ein Ablehnungsgrund (Leitplanke «keine Telemetrie», TSL §8.6) |
| A-08 (D1) | **Installationsskripte** | Python: nur Wheels (`no-build`); npm: `strictDepBuilds` meldet Build-Skripte | Laufzeit: keine Skripte. Werkzeuge: nur über Eintrag in `allowBuilds` |
| A-09 | **Sicherheitshistorie** | OSV-Abfrage | Keine offenen Einträge ohne Fix für die gewählte Version; kritischer Eintrag in den letzten 12 Monaten → Einzelentscheid |
| A-10 (D1) | **Kompatibilität** | `requires-python`, `engines`, Peer-Bereiche | Passt zu Python 3.14 bzw. Node 26 (TSL D-STK-01/02) und zu den gepinnten Peers |
| A-11 (D1) | **Mindestalter der Version** | Cooldown | Version mindestens 7 Tage alt (TSL §8.1); kürzer nur für Security-Fixes mit Review |
| A-12 | **Dokumentation** | TSL §4 und SBOM | Eintrag mit Zweck, Version, Lizenz, Wartung, Sicherheit, Alternative |

### 4.1 Entscheidungstabelle

Auswertung von oben nach unten; die erste zutreffende Zeile entscheidet.

| Nr. | Bedingung | Ergebnis | Wer entscheidet |
|---|---|---|---|
| D-01 | Lizenz in der betroffenen Spalte V, oder Lizenz fehlt | **Ablehnen** | Gate automatisch; Ausnahme nur nach Abschnitt 7.2 |
| D-02 | Bekannt bösartige Version (OSV `MAL-`) im Baum, oder offener kritischer Eintrag ohne Fix | **Ablehnen**, `MAL-` als Vorfall (TSL §8.5) | Gate automatisch |
| D-03 | Laufzeit: Telemetrie standardmässig aktiv, Netzzugriff beim Import, oder Installationsskript nötig | **Ablehnen** | Supply-Chain/Lizenz-Analyst |
| D-04 | A-05 nicht erfüllt (Namensähnlichkeit, jünger als 90 Tage ohne Begründung) | **Ablehnen** | Supply-Chain/Lizenz-Analyst |
| D-05 | Lizenz ED, oder A-06 im Bereich 11–25, oder A-03 nicht erfüllt, oder kritischer Eintrag in 12 Monaten (A-09) | **Einzelentscheid** | Abschnitt 7.1 |
| D-06 | Werkzeug mit Installationsskript oder Telemetrie mit belegtem Opt-out | **Einzelentscheid** | Supply-Chain/Lizenz-Analyst, Opt-out in TSL §8.6 eintragen |
| D-07 | Alle Kriterien A-01 bis A-12 erfüllt, Lizenz E oder EA mit erfüllbarer Auflage | **Annehmen** | Unabhängiger Code-Review plus Supply-Chain/Lizenz-Analyst (Engineering-Handbuch §9) |

### 4.2 PR-Nachweis (Pflichtblock bei neuer Abhängigkeit)

```text
Neue Abhängigkeit: <name> <version> (<ökosystem>, Laufzeit|Werkzeug)
Zweck (A-01): …
Lizenz (A-02): <SPDX-Ausdruck>, Klasse SaaS/On-Prem: …
Pflege/Herkunft (A-03/A-04): letztes Release …, Quell-Repo …, Attestierung ja/nein
Name geprüft (A-05): ja · Erstveröffentlichung …
Neue transitive Laufzeitpakete (A-06): n = …
Telemetrie/Netz/Skripte (A-07/A-08): keine | Opt-out …
OSV (A-09): … · Kompatibilität (A-10): … · Version älter als 7 Tage (A-11): ja
Entscheid (D-xx): …
```

## 5. Lockfile, Hash-Pinning, Indizes, Namensverwechslung

Gewähltes JS-Paketwerkzeug: **pnpm** (TSL §4.3; Version über das Feld `packageManager` fixiert). Annahme: Der Frontend-Track bestätigt pnpm im Repo-Skeleton.

### 5.1 Python mit uv

1. **P-01 (D1):** `uv.lock` wird eingecheckt. CI und Image-Build installieren nur mit `uv sync --locked`; ist das Lockfile nicht aktuell, bricht uv ab statt es zu aktualisieren (Q2). `--frozen` ist in CI verboten, weil es diese Prüfung überspringt (Q2).
2. **P-02 (D1):** Hash-Pinning: `uv.lock` enthält SHA-256-Hashes je Artefakt; `uv sync` prüft beim Herunterladen bzw. Installieren gegen diese Hashes (Q3, Sekundärquelle). Die Prüfung greift nur beim Holen eines Artefakts, deshalb baut CI immer aus leerer Umgebung. Bestätigung im Repo-Spike mit manipuliertem Hash (SUP-01).
3. **P-03 (D1):** `no-build = true`: Erfordert ein Paket den Bau aus Quelltext, bricht uv ab; eigene Workspace-Pakete sind davon ausgenommen (Q4). Einzelne Ausnahmen nur über `no-build-package` nach Abschnitt 7.
4. **P-04 (D1):** Cooldown `exclude-newer = "7 days"` (relative Dauer wird unterstützt, Monate und Jahre nicht; Q4). Ausnahme je Paket über `exclude-newer-package` nur für Security-Fixes, Änderung ist review-pflichtig.
5. **P-05 (D1):** `index-strategy` bleibt auf dem Standard `first-index`: uv nimmt ein Paket nur vom ersten Index, der es führt, und schützt so vor Dependency Confusion (Q5). `unsafe-first-match` und `unsafe-best-match` sind verboten.
6. **P-06:** Ein privater Index (z. B. interner Mirror oder spaCy-Modell-Wheels, TSL §4.6) wird mit `explicit = true` definiert und nur über `tool.uv.sources` einzelnen Paketen zugeordnet (Q5). Zugangsdaten nie in `pyproject.toml` oder `uv.lock`; uv speichert sie nicht im Lockfile (Q5) und erhält sie zur Laufzeit aus dem Secret Store der CI.
7. **P-07 (D1):** Interne Pakete (`packages/privacy`, `packages/contracts`) werden ausschliesslich als Workspace-Mitglieder über `tool.uv.sources` mit `workspace = true` eingebunden (UNVERIFIZIERT (Modellwissen): genaue Schlüsselbezeichnung im Spike bestätigen). `no-sources` ist in CI verboten, weil sonst die Zuordnung ignoriert wird (Q4).
8. **P-08:** Die uv-Version selbst ist in CI fixiert (TSL §4.2) und wird wie eine Abhängigkeit aktualisiert.

### 5.2 Frontend mit pnpm

1. **N-01 (D1):** `pnpm-lock.yaml` wird eingecheckt. CI installiert mit `--frozen-lockfile`; die Option schlägt fehl, wenn Lockfile und Manifest nicht übereinstimmen, und ist in CI standardmässig aktiv (Q6). Sie wird trotzdem explizit gesetzt.
2. **N-02 (D1):** Hash-Pinning über die Integritätsangaben im Lockfile (UNVERIFIZIERT (Modellwissen): Feld `integrity` mit SHA-512 je Tarball). Lockfile-Scanner müssen das Format mit zwei Dokumenten verarbeiten (Q7).
3. **N-03 (D1):** `minimumReleaseAge: 10080` (eine Woche; Standard 1440 Minuten, Q7).
4. **N-04 (D1):** `strictDepBuilds` bleibt aktiv (Standard, Q7); `allowBuilds` ist zu Beginn leer, jeder Eintrag ist review-pflichtig. `dangerouslyAllowAllBuilds` ist verboten (Q7).
5. **N-05 (D1):** `blockExoticSubdeps` bleibt aktiv (Standard, Q7): keine transitiven Pakete aus Git oder Tarball-URLs.
6. **N-06:** `trustPolicy: no-downgrade` blockiert Pakete, deren Vertrauensstufe gegenüber früheren Releases gesunken ist (Q7). Ausnahmen über `trustPolicyExclude` nur nach Abschnitt 7.
7. **N-07 (D1):** Interne Pakete werden mit dem Protokoll `workspace:` referenziert; pnpm löst sie dann ausschliesslich lokal auf und schlägt fehl statt auf die Registry auszuweichen (Q8).
8. **N-08:** Private Pakete erhalten einen eigenen npm-Scope; Zuordnung zu einer privaten Registry über `namedRegistries` (Q7) bzw. Scope-Registry in `.npmrc`. Kein Auth-Token im Repository.

### 5.3 Gemeinsame Regeln gegen Namensverwechslung

| Nr. | Regel | Durchsetzung |
|---|---|---|
| S-01 (D1) | Jede Änderung an `uv.lock`, `pnpm-lock.yaml`, `pyproject.toml`, `package.json`, `pnpm-workspace.yaml`, `.npmrc` braucht Freigabe der Prüfrolle Supply-Chain/Lizenz-Analyst | CODEOWNERS, Branch-Schutz |
| S-02 | CI listet im PR alle Paketnamen, die im Lockfile neu sind, mit Erstveröffentlichungsdatum | CI-Job (SUP-01) |
| S-03 | Interne Paketnamen tragen ein eindeutiges Präfix bzw. einen eigenen Scope; Präfix und Scope werden in den öffentlichen Registries vorsorglich reserviert (Annahme: per ADR festzulegen) | ADR, einmaliger Schritt |
| S-04 (D1) | Neue Pakete werden von der Registry-Seite des Projekts übernommen, nie aus Suchergebnissen, Chat-Vorschlägen oder KI-Antworten abgetippt (Risiko erfundener Paketnamen) | Review A-05 |
| S-05 | Installation in CI läuft ohne Zugriff auf Signier-, Deploy- und Provider-Secrets (TSL RISK-STK-02) | Workflow-Rechte, `zizmor` |

## 6. Automatische Lizenzprüfung: Werkzeugvergleich

Versionen und Lizenzen aus Registry-Abfragen vom 14.12.2026.

| Werkzeug | Ökosystem | Version (Datum) | Lizenz | Funktion für dieses Gate | Bewertung |
|---|---|---|---|---|---|
| pip-licenses | Python | 6.0.2 (12.12.2026) | MIT | Liest installierte Pakete einer Umgebung (`--python`); `--allow-only`, `--fail-on`, `--warn-on`, `--partial-match`; Quelle wählbar über `--from` (Q9, Q10) | Gut als Gate auf der aus `uv.lock` gebauten Umgebung; vergleicht Metadaten-Strings, deshalb Normalisierung nach L-05 nötig |
| licensecheck | Python | 2026.0.8 (18.06.2026), Python ≥ 3.12 | MIT | Prüft Kompatibilität der Abhängigkeitslizenzen mit der Projektlizenz, liest `pyproject.toml` (Q11) | Setzt einen Lizenzentscheid für den eigenen Code voraus (offen, TSL D-STK-14); Funktionsumfang darüber hinaus UNVERIFIZIERT (Modellwissen) |
| liccheck | Python | 0.9.2 (22.09.2023) | Apache-2.0 | Allow-/Deny-Liste für Requirements (Q12) | Kein Release seit über drei Jahren → nicht verwenden (A-03) |
| ScanCode Toolkit | alle (Textscan) | 33.0.0 (01.12.2026) | `Apache-2.0 AND CC-BY-4.0` (Software / Daten) | Erkennt Lizenzen und Copyright im Quelltext und in Artefakten (Q13, Q14) | Für Release-Audit und `THIRD_PARTY_NOTICES` geeignet; Laufzeit und Grösse für jeden PR UNVERIFIZIERT (Modellwissen) |
| `pnpm licenses list` | npm | pnpm 12.29.0 (10.12.2026) | MIT | Inventar aus `pnpm-lock.yaml`, `--json`, `--prod`, `--dev`, `--recursive`; **keine** Allow-/Deny-Liste dokumentiert (Q15) | Zuverlässige Datenquelle für pnpm; Gate-Logik als kleines Prüfskript (Standardbibliothek) über die JSON-Ausgabe |
| license-checker-rseidelsohn | npm | 5.0.1 (27.05.2026), Node ≥ 24 | BSD-3-Clause | `--onlyAllow`, `--failOn`, `--production`, `--excludePackages`, SPDX-Ausdrücke; liest `node_modules` über `@npmcli/arborist`; pnpm-Layout nicht dokumentiert (Q16) | Kandidat; Verhalten mit pnpm-Layout im Spike prüfen |
| @onebeyond/license-checker | npm | 2.2.0 (22.01.2026) | MIT | `--allowOnly`, `--failOn`, SPDX-Ausdrücke (Q17) | Alternative; pnpm-Unterstützung nicht dokumentiert |
| license-checker | npm | 25.0.1 (10.01.2019) | BSD-3-Clause | – | Seit 2019 ohne Release → nicht verwenden |
| OSV-Scanner | Python und npm | 2.7.1 (09.11.2026) | Apache-2.0 | `--licenses="<SPDX-Liste>"` meldet Verstösse; Lizenzdaten von deps.dev; Overrides je Paket in der Konfiguration (Q18, Q19) | Bereits im Scanner-Satz (TSL D-STK-12); ein Werkzeug für beide Lockfiles. Unterstützung von `uv.lock` und aktuellem `pnpm-lock.yaml`: UNVERIFIZIERT (Modellwissen), im Spike prüfen. Braucht Netzzugriff auf deps.dev in CI |
| grant | SBOM, Images, Verzeichnisse | 0.8.0 (16.11.2026) | Apache-2.0 | `grant check` gegen Allow-/Deny-Liste, Eingabe u. a. SPDX-SBOM, JSON-Ausgabe für CI (Q20, Q21) | Passt zur Prüfung des fertigen Images (SBOM aus Syft); Exit-Codes nicht dokumentiert → Spike |
| dependency-review-action | GitHub-PR-Diff | Version nicht geprüft | MIT (UNVERIFIZIERT (Modellwissen)) | `allow-licenses` mit SPDX; Daten von ClearlyDefined; nicht erkannte Lizenzen werden gemeldet, lassen den Check aber nicht scheitern; `deny-licenses` ist veraltet; private Repositories brauchen GitHub Advanced Security (Q22) | Nützlich als zusätzliche PR-Sicht im öffentlichen Repo; als alleiniges Gate ungeeignet (unbekannte Lizenz scheitert nicht, entgegen Abschnitt 3 letzte Zeile) |

### 6.1 Empfehlung

| Ebene | Werkzeug | Begründung |
|---|---|---|
| PR-Gate Python (D1) | pip-licenses mit `--allow-only` auf der Umgebung aus `uv sync --locked --no-dev` plus Normalisierungstabelle | Aktiv gepflegt, prüft genau das, was installiert wird, keine Netzabhängigkeit |
| PR-Gate npm (D1) | `pnpm licenses list --json --prod` plus Prüfskript gegen die Erlaubnisliste | Nutzt das Lockfile des gewählten Werkzeugs, kein Layout-Risiko; Skript nur Standardbibliothek |
| Zweitprüfung beider Ökosysteme | OSV-Scanner `--licenses` | Unabhängige Datenquelle (deps.dev), ohnehin im Scanner-Satz; nach erfolgreichem Spike Pflicht-Check |
| Release-Gate (Image) | grant auf der Syft-SBOM; ScanCode für `THIRD_PARTY_NOTICES` vor On-Prem-Auslieferungen | Prüft das tatsächlich ausgelieferte Artefakt einschliesslich Betriebssystempaketen |
| Optional | dependency-review-action mit `allow-licenses` | Sichtbarkeit im PR, kostenlos im öffentlichen Repo |

Die Erlaubnisliste liegt maschinenlesbar an genau einer Stelle (Vorschlag `docs/licenses/license-policy.toml`, Spalten wie Abschnitt 3); alle Werkzeugkonfigurationen werden daraus erzeugt oder dagegen geprüft.

## 7. Ausnahmeprozess

### 7.1 Einzelentscheid (Klasse ED, Entscheidungstabelle D-05/D-06)

| Schritt | Rolle | Inhalt | Frist |
|---|---|---|---|
| 1 Antrag | Autor des PR | Eintrag im Ausnahmeregister (7.3) mit Begründung, geprüften Alternativen, betroffener Spalte (SaaS, On-Prem, Werkzeug) | mit dem PR |
| 2 Fachprüfung | Supply-Chain/Lizenz-Analyst | Auflagen, Ersetzbarkeit, Auswirkung auf On-Prem | 2 Arbeitstage (Annahme) |
| 3 Entscheid | Tech Lead; bei On-Prem-Spalte oder Lizenzthema zusätzlich Owner LeLu KLG | Annahme mit Auflagen oder Ablehnung | 5 Arbeitstage (Annahme) |
| 4 Rechtliche Prüfung | externe Rechtsberatung | Pflicht vor erster Auslieferung bei Copyleft- oder Sonderlizenzen | vor Release-Gate On-Prem |
| 5 Nachweis | Autor | Registereintrag gemergt, Ticket verlinkt, Werkzeug-Override verweist auf Register-ID | im selben PR |

### 7.2 Ausnahmen von Klasse V

Nur für Werkzeuge (nie für Laufzeit oder Auslieferung), nur mit Entscheid Owner LeLu KLG und vorliegender rechtlicher Prüfung. Laufzeit-Ausnahmen von V sind nicht vorgesehen; nötig wäre ein Änderungsvorschlag an dieser Richtlinie per ADR.

### 7.3 Befristung und Nachweisort

1. **X-01:** Nachweisort ist `docs/licenses/dependency-exceptions.toml` im Repository (öffentlich; keine vertraulichen Inhalte, Begründung sachlich). Felder: `id` (`EXC-nnn`), `package`, `version_range`, `ecosystem`, `license`, `class`, `scope`, `reason`, `alternatives`, `conditions`, `approved_by_role`, `approved_on`, `expires_on`, `ticket`.
2. **X-02:** Höchstdauer 180 Tage für Lizenzausnahmen, 90 Tage für Ausnahmen von Aufnahmekriterien (A-03, A-06, A-09) (Annahme). Sicherheitsausnahmen folgen TSL §8.5 und werden zusätzlich als VEX-Aussage abgelegt.
3. **X-03:** CI scheitert, wenn eine Ausnahme abgelaufen ist oder ein Werkzeug-Override keine gültige Register-ID trägt.
4. **X-04:** Eine Ausnahme gilt nur für den angegebenen Versionsbereich; ein Update ausserhalb des Bereichs erfordert einen neuen Antrag.
5. **X-05:** Quartalsweise Durchsicht aller offenen Ausnahmen zusammen mit der Komponentenliste (TSL §8.4).

## 8. Aktualisierungsrhythmus

Es gilt TSL §8.4 (Kadenz) und §8.5 (Fristen). Ergänzend:

1. **U-01:** Jedes Update-PR durchläuft dasselbe Lizenz-Gate wie eine Neuaufnahme (L-03).
2. **U-02:** Updates von Laufzeitabhängigkeiten werden nicht automatisch gemergt; Werkzeuge dürfen bei grüner CI automatisch gemergt werden, ausser bei Lizenzänderung oder neuem Installationsskript.
3. **U-03:** Das Update-Werkzeug (Renovate laut TSL D-STK-11) respektiert dieselben Cooldowns wie uv und pnpm, damit keine PRs entstehen, die am Lockfile-Gate scheitern.

## 9. Änderungsvorschläge und Hinweise zu bestehenden Dokumenten

| Nr. | Gegenstand | Vorschlag | Begründung |
|---|---|---|---|
| ÄV-01 | Master v0.2 §02 «Gepinnte Versionen nach Kompatibilitäts- und Lizenzcheck» | **Änderungsvorschlag:** ergänzen um «Lizenzcheck gegen die SPDX-Erlaubnisliste, getrennt nach SaaS, Auslieferung und Werkzeug, als CI-Gate» | Die Spec nennt den Check ohne Massstab (TSL GAP-STK-04) |
| ÄV-02 | TSL §4.6 und §6 schreiben «LGPL-LR» | Als `LicenseRef-LGPL-LR` führen | Nicht in der SPDX-Liste (Q1); Werkzeuge würden die Angabe sonst als unbekannt werten |
| ÄV-03 | TSL §6 Allowlist enthält `AFL-3.0` | Beibehalten, aber Spalte On-Prem auf EA (Hinweispflicht) | Konsistenz mit Abschnitt 3; vor Pilot rechtlich prüfen |

## 10. Quellen (Abruf 14.12.2026)

| Nr. | Quelle |
|---|---|
| Q1 | SPDX License List, Stand 25.11.2026: https://raw.githubusercontent.com/spdx/license-list-data/main/json/licenses.json und `…/json/exceptions.json` |
| Q2 | uv, Locking and syncing: https://docs.astral.sh/uv/concepts/projects/sync/ |
| Q3 | Sekundärquelle zur Hash-Prüfung von `uv sync`: https://pydevtools.com/handbook/how-to/how-to-pin-dependencies-with-hashes-in-uv/ |
| Q4 | uv Settings-Referenz (`exclude-newer`, `no-build`, `index-strategy`, `no-sources`, `require-hashes`, `verify-hashes`): https://docs.astral.sh/uv/reference/settings/ |
| Q5 | uv Package indexes: https://docs.astral.sh/uv/concepts/indexes/ |
| Q6 | pnpm install: https://pnpm.io/cli/install |
| Q7 | pnpm Supply-chain security: https://pnpm.io/supply-chain-security |
| Q8 | pnpm Workspaces: https://pnpm.io/workspaces |
| Q9 | PyPI-JSON pip-licenses: https://pypi.org/pypi/pip-licenses/json |
| Q10 | Projektbeschreibung pip-licenses (Teil von Q9) |
| Q11 | PyPI-JSON licensecheck: https://pypi.org/pypi/licensecheck/json |
| Q12 | PyPI-JSON liccheck: https://pypi.org/pypi/liccheck/json |
| Q13 | PyPI-JSON scancode-toolkit: https://pypi.org/pypi/scancode-toolkit/json |
| Q14 | ScanCode NOTICE: https://raw.githubusercontent.com/aboutcode-org/scancode-toolkit/develop/NOTICE |
| Q15 | pnpm licenses: https://pnpm.io/cli/licenses ; npm-Registry https://registry.npmjs.org/pnpm |
| Q16 | https://registry.npmjs.org/license-checker-rseidelsohn ; README https://raw.githubusercontent.com/RSeidelsohn/license-checker-rseidelsohn/master/README.md |
| Q17 | https://registry.npmjs.org/@onebeyond/license-checker ; ältere Kandidaten https://registry.npmjs.org/license-checker , https://registry.npmjs.org/license-compliance (4.0.0, MIT, 30.07.2026) |
| Q18 | Go-Modul-Proxy: https://proxy.golang.org/github.com/google/osv-scanner/v2/@latest ; Lizenz https://raw.githubusercontent.com/google/osv-scanner/main/LICENSE |
| Q19 | OSV-Scanner License scanning: https://google.github.io/osv-scanner/usage/license-scanning/ |
| Q20 | Go-Modul-Proxy: https://proxy.golang.org/github.com/anchore/grant/@latest ; Lizenz https://raw.githubusercontent.com/anchore/grant/main/LICENSE |
| Q21 | grant README: https://raw.githubusercontent.com/anchore/grant/main/README.md |
| Q22 | dependency-review-action README: https://raw.githubusercontent.com/actions/dependency-review-action/main/README.md |

## 11. Auswirkungen auf das Backlog

| Ticket | Ergänzung |
|---|---|
| SUP-01 | Regeln P-01 bis P-08, N-01 bis N-08, S-01, S-02; Negativtest mit manipuliertem Hash in beiden Ökosystemen |
| LIC-01 | `docs/licenses/license-policy.toml` aus Abschnitt 3; Gates nach 6.1; Normalisierungstabelle L-05 |
| LIC-01a (neu) | Spike: OSV-Scanner mit `uv.lock` und `pnpm-lock.yaml`, grant-Exit-Codes, license-checker-rseidelsohn mit pnpm-Layout; Ergebnis entscheidet über Pflicht-Checks |
| LIC-02 | ScanCode-Lauf vor On-Prem-Auslieferung als Eingabe für `THIRD_PARTY_NOTICES` |
| SUP-03 | Ausnahmeregister `docs/licenses/dependency-exceptions.toml` mit Ablaufprüfung X-03 |

## 12. Offene Punkte

1. **Lizenz des eigenen Codes (TSL D-STK-14):** bestimmt, ob `licensecheck` sinnvoll ist und ob einzelne ED-Lizenzen tragbar sind. Empfehlung: Entscheid durch Owner LeLu KLG vor dem ersten Release.
2. **Rechtliche Prüfung erforderlich** für die Einstufungen in Abschnitt 3, insbesondere `Unlicense`/`CC0-1.0` in CH, LGPL bei On-Prem, `CC-BY-SA-4.0` und `LicenseRef-LGPL-LR`.
3. **Schwellenwerte** A-05 (90 Tage), A-06 (10/25 Pakete), Fristen in 7.1 und Befristungen X-02 sind Annahmen; nach drei Monaten anhand realer Lockfiles überprüfen.
4. **Spike LIC-01a** offen: Lockfile-Unterstützung von OSV-Scanner, Exit-Codes von grant, pnpm-Layout bei license-checker-rseidelsohn, Bestätigung der Hash-Prüfung von `uv sync` (P-02) und des Integritätsfelds in `pnpm-lock.yaml` (N-02).
5. **Präfix bzw. Scope für interne Pakete (S-03)** per ADR festlegen und in PyPI und npm reservieren.
