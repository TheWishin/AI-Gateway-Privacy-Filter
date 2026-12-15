# Format des maschinenlesbaren Backlogs `backlog.json`

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 (P01–P11), §10 (T01–T20), §11 (Spec-Tickets, Roadmap); Charter §13 (Demo-Schnitt D1); `docs/backlog/release-plan.md`; `docs/backlog/release-d1-demo.md`; `docs/backlog/stories/epic-01-gateway-api.md`, `epic-02-erkennung-regeln.md`; Anforderungskatalog Teil A und B

## 1. Zweck

1. `docs/backlog/backlog.json` ist die maschinenlesbare Fassung des Backlogs. Werkzeuge (Board-Import, Abhängigkeitsgraph, Release-Auswertung) lesen nur diese Datei.
2. Inhaltlich massgeblich bleiben Release-Plan, D1-Ticketdokument und Story-Dokumente. Die JSON-Datei wiederholt deren Abnahmekriterien nur in Kurzform und verweist für Details auf die Quelle (`source`).
3. Alle Inhalte sind synthetisch. Die Datei enthält keine Preise, Kundennamen, Personennamen oder Schlüssel.

## 2. Dateiaufbau

| Schlüssel (Wurzel) | Typ | Inhalt |
|---|---|---|
| `schema_version` | Ganzzahl | Formatversion, derzeit `1` |
| `title`, `status`, `as_of` | Text | Titel, Dokumentstatus, Stand (`2026-12`) |
| `format_doc` | Text | Pfad zu diesem Dokument |
| `sources` | Liste Text | Quelldokumente |
| `conventions` | Objekt | Wertebereiche für `priority`, Bedeutung von `estimate_pd`, `estimate_basis`, `tests`; `synthetic_only: true` |
| `releases` | Liste Objekt | fünf Releases (Abschnitt 3) |
| `epics` | Liste Objekt | 16 Epics (Abschnitt 4) |
| `tickets` | Liste Objekt | 78 Tickets (Abschnitt 5) |

Kodierung UTF-8, Einrückung zwei Leerzeichen, Umlaute unmaskiert.

## 3. Releases

| Feld | Pflicht | Werte |
|---|---|---|
| `id` | ja | `D1`, `R0`, `R1`, `R2`, `PILOT` |
| `order` | ja | 1 bis 5; bestimmt die Release-Reihenfolge für die Prüfung in Regel 6 |
| `title`, `goal` | ja | Kurzname und Ziel in einem Satz (aus Release-Plan §2) |
| `gate` | ja | `G-D1`, `G-R0`, `G-R1`, `G-R2`, `G-RC, G-PILOT` |
| `master_phase` | ja | Zuordnung zu den Phasen S0–S7 aus Master §11 |
| `target` | nein | festes Datum, nur D1 (`2026-12-15 (abends)`); sonst `null` |
| `duration_assumption` | ja | Dauer als Annahme aus dem Release-Plan |

## 4. Epics

| Feld | Pflicht | Werte |
|---|---|---|
| `id` | ja | `DISC`, `ARCH`, `SEC`, `IAM`, `DB`, `API`, `PRIV`, `POL`, `ROUTE`, `AUD`, `COST`, `UI`, `OPS`, `QA`, `LEG`, `PILOT` |
| `title` | ja | deutscher Kurzname |
| `spec_tickets` | ja | zugehörige Spec-Tickets aus Master §11 |
| `master_ref` | ja | Quellverweis |

## 5. Tickets

### 5.1 Pflichtfelder

| Feld | Typ | Regel |
|---|---|---|
| `id` | Text | eindeutig; Muster `<EPIC>-nn` (Spec-Tickets wie `PRIV-01` unverändert), `D1-nn`, `ST-API-nn`, `ST-RULE-nn` |
| `title` | Text | Deutsch, ein Pull Request liefert das Ticket |
| `epic` | Text | genau eine Epic-ID aus Abschnitt 4 (Haupt-Epic) |
| `release` | Text | genau eine Release-ID aus Abschnitt 3 |
| `priority` | Text | `must`, `should`, `could` (Bedeutung wie Must/Should in Master §01) |
| `depends_on` | Liste Text | IDs vorhandener Tickets; leer erlaubt |
| `estimate_pd` | Zahl > 0 | Personentage à 8 h; **Annahme**, siehe `estimate_basis` |
| `requirements` | Liste Text, nicht leer | `P01`–`P11` (Master §01) oder IDs aus dem Anforderungskatalog: `FR-`, `NFR-`, `SEC-`, `PRV-`, `OPS-`, `UX-`, `QA-`, `CON-`, `DAT-`, `API-` mit drei Ziffern |
| `tests` | Liste Text, nicht leer | `T01`–`T20` (Master §10), `T21`–`T31` (Vorschläge aus `docs/quality/teststrategie.md` 9.3, nicht Teil der Spezifikation) oder `<ebene>: <beschreibung>` mit Ebene `unit`, `api`, `integration`, `e2e`, `security`, `contract`, `ci`, `component`, `manual`, `review` |
| `acceptance` | Liste Text, nicht leer | prüfbare Kurzkriterien; bei Stories zusätzlich Verweis auf die vollständigen Kriterien im Story-Dokument |

Eine Test-ID in `tests` heisst: Das Ticket trägt zu diesem Test bei. Ob der Nachweis im jeweiligen Release «Teil» oder «Voll» ist, steht im Release-Plan §9.

### 5.2 Optionale Felder

| Feld | Werte | Verwendung |
|---|---|---|
| `type` | `demo`, `spec`, `story`, `task` | `demo` = D1-Ticket; `spec` = Spec-Ticket aus Master §11; `story` = ST-API/ST-RULE; `task` = neues Ticket aus Release-Plan |
| `source` | Pfad | Quelldokument mit den vollständigen Kriterien |
| `secondary_epics` | Liste | weitere betroffene Epics (z. B. D1-09: `AUD`, `COST`) |
| `covers` | Liste Story-IDs | nur D1: Stories, die das Ticket teilweise vorzieht; keine Abhängigkeit |
| `spec_ticket` | ID | Spec-Ticket, aus dem ein Teil herausgelöst wurde (z. B. `PRIV-05` aus `PRIV-01`) |
| `spec_done` | Text | Done-Kriterium aus Master §11 |
| `spec_depends_on` | Liste | ursprüngliche Abhängigkeit aus Master §11 oder Story, wenn `depends_on` davon abweicht |
| `change_note` | Text | Begründung der Abweichung |
| `starts_in` | Release-ID | Ticket startet früher als sein Abnahme-Release (`LEG-01`, `QA-01` ab R0) |
| `estimate_basis` | `d1_hours`, `story_size_upper`, `assumption` | Herkunft der Schätzung (Abschnitt 6) |
| `estimate_h`, `size`, `branch` | Zahl, Text, Text | nur D1: Stunden, Grösse, Branch-Name aus `release-d1-demo.md` |
| `size`, `stage`, `d1_scope` | Text | nur Stories: T-Shirt-Grösse, Stufe S0–S7, D1-Zuordnung aus dem Story-Dokument |
| `refs` | Liste Text | Verweise auf Master-Kapitel, Charter, Fachdokumente |

## 6. Schätzgrundlage

| `estimate_basis` | Berechnung | Tickets |
|---|---|---|
| `d1_hours` | Stunden aus `release-d1-demo.md` ÷ 8, auf zwei Stellen gerundet | D1-01 bis D1-13 |
| `story_size_upper` | Obergrenze der Grösse im jeweiligen Story-Dokument. Epic 01: XS 0.5, S 2, M 5, L 10, XL 15. Epic 02: XS 1, S 3, M 5, L 10 | ST-API-01 bis -18, ST-RULE-01 bis -16 |
| `assumption` | Schätzung des TPO ohne Messung | alle übrigen |

Story-Schätzungen enthalten den Teil, den D1 bereits vorzieht. Sie sind deshalb zu hoch (siehe Offene Punkte, Nr. 1).

## 7. Regeln

1. Jede Ticket-ID kommt genau einmal vor.
2. Jede ID in `depends_on` existiert in `tickets`.
3. Der Abhängigkeitsgraph ist zyklenfrei.
4. Jedes Ticket hat mindestens eine Anforderung, einen Test und ein Abnahmekriterium. Jede Anforderungs-ID ausser `P01`–`P11` steht im Anforderungskatalog.
5. D1-01 bis D1-13 sind vollständig vorhanden und tragen `release: "D1"`.
6. Ein Ticket hängt nie von einem Ticket eines späteren Release ab (`order` der Abhängigkeit ≤ `order` des Tickets).
7. Weicht `depends_on` von Master §11 oder vom Story-Dokument ab, stehen `spec_depends_on` und `change_note` im Ticket.
8. `covers` drückt Vorziehen aus, nicht Abhängigkeit. Stories bauen über `depends_on` auf dem D1-Ticket auf (z. B. ST-RULE-01 → D1-03).
9. Schlüsselformate, E-Mail-Adressen und Kennzeichen erscheinen in der Datei nicht als Beispielwerte. E-Mail-Adressen wären nur mit reservierten Domains zulässig (Charter §11).

## 8. Abweichungen der Abhängigkeiten gegenüber Master §11

| Ticket | Master §11 | `depends_on` | Grund |
|---|---|---|---|
| API-01 | DB-01 | SEC-01, ST-API-01 bis -03 | DB-01 (RLS) liegt in R2 (Release-Plan ÄV-01); API-01 schliesst die Vertrags-Stories ab |
| AUD-01 | DB-01 | DB-02, D1-09 | wie oben; neues Ticket DB-02 (tenant_id, Standardmandant) in R0 |
| ST-API-05 | IAM-01, DB-01, ST-API-03 | ST-API-03, D1-09 | OIDC-Anteil wandert zu IAM-01 (R2) |
| ARCH-01 | DISC-01 | DISC-01, PRIV-04, D1-13 | Spike-Ergebnis ist Input für ADR-003; Threat Model auf Stand nach D1 |
| IAM-01 | SEC-01 | SEC-01, ARCH-01, D1-10 | ADR-002 (IdP) vor OIDC |
| QA-01 | «alle Must» | zehn abschliessende Tickets | maschinell prüfbare Auflösung |
| PILOT-01 | QA-01, LEG-01 | zusätzlich OPS-04 | Incident-Kontakte vor Pilot (Master §04) |

Neue Tickets ohne Spec-Vorlage: DB-02, OPS-02, ARCH-02 (R0); PRIV-04 (R0) und PRIV-05 (R1) aus PRIV-01; POL-02, UI-02, DB-03, COST-02, ROUTE-02 (R2); OPS-03, OPS-04, OPS-05 (PILOT). Alle stammen aus dem Release-Plan §5 und §10.

## 9. Prüfung (ausgeführt)

Arbeitsverzeichnis: Repository-Wurzel. Nur Python-Standardbibliothek, kein Skript im Repository.

**Befehl 1: JSON-Syntax**

```bash
python3 -m json.tool docs/backlog/backlog.json > /dev/null && echo "json.tool: OK"
```

Ergebnis:

```text
json.tool: OK
```

**Befehl 2: Inhaltsprüfung (Regeln 1 bis 6 und 9)**

```bash
python3 - <<'EOF'
import json, re, glob, collections
d = json.load(open("docs/backlog/backlog.json", encoding="utf-8"))
T = d["tickets"]; ids = [t["id"] for t in T]; err = []
req = ["id","title","epic","release","priority","depends_on","estimate_pd","requirements","tests","acceptance"]
rel = {r["id"]: r["order"] for r in d["releases"]}; epi = {e["id"] for e in d["epics"]}
dup = [i for i, c in collections.Counter(ids).items() if c > 1]
if dup: err.append(f"doppelte IDs: {dup}")
byid = {t["id"]: t for t in T}
cat = " ".join(open(f, encoding="utf-8").read() for f in glob.glob("docs/requirements/anforderungskatalog-teil-*.md"))
rq = re.compile(r"^(P(0[1-9]|1[01])|(FR|NFR|SEC|PRV|OPS|UX|QA|CON|DAT|API)-\d{3})$")
tq = re.compile(r"^(T(0[1-9]|[12]\d|3[01])|(unit|api|integration|e2e|security|contract|ci|component|manual|review): .+)$")
for t in T:
    for k in req:
        if k not in t: err.append(f"{t['id']}: Feld {k} fehlt")
    if t["release"] not in rel: err.append(f"{t['id']}: Release {t['release']}")
    if t["epic"] not in epi: err.append(f"{t['id']}: Epic {t['epic']}")
    if t["priority"] not in d["conventions"]["priority"]: err.append(f"{t['id']}: Priorität")
    if not (isinstance(t["estimate_pd"], (int, float)) and t["estimate_pd"] > 0): err.append(f"{t['id']}: estimate_pd")
    for k in ("requirements", "tests", "acceptance"):
        if not t[k]: err.append(f"{t['id']}: {k} leer")
    for r in t["requirements"]:
        if not rq.match(r): err.append(f"{t['id']}: Anforderungs-ID {r} ungültig")
        elif not r.startswith("P") and f"| {r} |" not in cat: err.append(f"{t['id']}: {r} nicht im Anforderungskatalog")
    for x in t["tests"]:
        if not tq.match(x): err.append(f"{t['id']}: Test {x} ungültig")
    for dep in t["depends_on"]:
        if dep not in byid: err.append(f"{t['id']}: depends_on {dep} unbekannt")
        elif rel[byid[dep]["release"]] > rel[t["release"]]: err.append(f"{t['id']}: hängt von späterem Release ab ({dep})")
# Zyklen (Kahn)
indeg = {i: 0 for i in ids}; succ = collections.defaultdict(list)
for t in T:
    for dep in t["depends_on"]:
        if dep in byid: indeg[t["id"]] += 1; succ[dep].append(t["id"])
q = [i for i in ids if indeg[i] == 0]; seen = 0
while q:
    n = q.pop(); seen += 1
    for s in succ[n]:
        indeg[s] -= 1
        if indeg[s] == 0: q.append(s)
if seen != len(ids): err.append("Zyklus im Abhängigkeitsgraphen")
d1 = [f"D1-{i:02d}" for i in range(1, 14)]
miss = [i for i in d1 if i not in byid or byid[i]["release"] != "D1"]
if miss: err.append(f"D1-Tickets fehlen/falsches Release: {miss}")
st = [i for i in ids if i.startswith(("ST-API-", "ST-RULE-"))]
raw = open("docs/backlog/backlog.json", encoding="utf-8").read()
mails = [m for m in re.findall(r"[\w.+-]+@[\w.-]+", raw) if not re.search(r"@(example\.(com|org|net|test)|[\w.-]+\.(test|example|invalid))$", m)]
if mails: err.append(f"nicht reservierte E-Mail-Adressen: {mails}")
c = collections.Counter(t["release"] for t in T)
pd = collections.defaultdict(float)
for t in T: pd[t["release"]] += t["estimate_pd"]
print("Tickets:", len(T), "| je Release:", dict(c))
print("Personentage je Release:", {k: round(v, 2) for k, v in pd.items()})
print("D1-01..D1-13 vorhanden mit release D1:", not miss, "| ST-API/ST-RULE:", len(st))
print("Kanten:", sum(len(t["depends_on"]) for t in T), "| Zyklen:", seen != len(ids))
print("FEHLER:" if err else "Check: OK (0 Fehler)"); [print(" -", e) for e in err]
EOF
```

Ergebnis:

```text
Tickets: 78 | je Release: {'D1': 13, 'R0': 11, 'R1': 39, 'R2': 8, 'PILOT': 7}
Personentage je Release: {'D1': 6.88, 'R0': 38.0, 'R1': 172.0, 'R2': 49.0, 'PILOT': 38.0}
D1-01..D1-13 vorhanden mit release D1: True | ST-API/ST-RULE: 34
Kanten: 185 | Zyklen: False
Check: OK (0 Fehler)
```

Gegenprobe der Zyklenerkennung: Im Arbeitsspeicher wurde zusätzlich die Kante D1-01 → D1-13 gesetzt. Die Prüfung meldete den Zyklus (`True`). Die Datei wurde dabei nicht verändert.

## 10. Kennzahlen

| Release | Tickets | davon Stories | Summe `estimate_pd` (Annahme) |
|---|---|---|---|
| D1 | 13 | 0 | 6.88 (55 h) |
| R0 | 11 | 3 | 38 |
| R1 | 39 | 31 | 172 |
| R2 | 8 | 0 | 49 |
| PILOT | 7 | 0 | 38 (nur Teamanteil; Pentest und rechtliche Prüfung extern) |

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Summe R1 (172 PT) liegt weit über der Kapazität aus Master §11 (zwei Entwickler, Release-Plan: vier Wochen, rund 40 PT). Ursache: Story-Obergrenzen und Vorarbeit aus D1 nicht abgezogen | a) Neuschätzung nach G-D1; b) R1 teilen; c) Team vergrössern | a, danach b falls nötig (Release-Plan OP-08) |
| 2 | Die Stories aus `epic-04-policy-transformation.md` (ST-POL-01 bis -21) sind noch nicht enthalten; POL-01, POL-02 und PRIV-02 decken sie vorerst ab | a) nach Abnahme des Story-Dokuments als eigene Tickets aufnehmen; b) bei Spec-Tickets belassen | a |
| 3 | Zwei Grössenskalen in den Story-Dokumenten (Epic 01: S bis 2 PT, Epic 02: S bis 3 PT) | a) eine gemeinsame Skala festlegen; b) beibehalten mit `estimate_basis` | a beim nächsten Schätz-Termin |
| 4 | Testverweise `T21`–`T31` sind Vorschläge der Teststrategie, nicht Teil der Spezifikation | a) in Master v0.3 übernehmen; b) als Vorschlag kennzeichnen wie hier | a |
| 5 | Kein Feld für Ticketstatus und Verantwortliche (Rolle) | a) `status` und `owner_role` in `schema_version` 2 ergänzen; b) nur im Board führen | a vor Start R0 |
