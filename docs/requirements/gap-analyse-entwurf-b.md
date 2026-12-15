# Gap-Analyse Entwurf B — Umsetzbarkeit und reale Nutzung

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Gap-Analyst (Umsetzbarkeit, Betriebs- und Produktrisiken) · Bezug: Master-Spezifikation v0.2

## 1. Zweck, Methode, Abgrenzung

Dieses Dokument prüft die Master-Spezifikation v0.2 als Red Team aus Sicht «Umsetzbarkeit und reale Nutzung». Zwölf End-to-End-Szenarien werden Schritt für Schritt gegen den Request Lifecycle (Master v0.2 §02) durchgespielt. Gesucht werden Stellen, an denen die Spezifikation nicht sagt, was passieren muss, und Stellen, an denen Anforderungen nicht gleichzeitig erfüllbar sind.

- **Abgrenzung:** Reine Wortlaut- und Konsistenzprüfung liegt bei Track gap-a, fachliche Tiefenprüfungen bei den Fach-Tracks. Überschneidungen sind möglich und werden bei der Zusammenführung bereinigt.
- **Belegregel:** Jede Aussage verweist auf eine Spec-Stelle («Master v0.2 §NN …»), auf eine geprüfte Quelle (Q1–Q9, Abschnitt 9) oder ist als **Annahme** bzw. **UNVERIFIZIERT (Modellwissen)** markiert.
- **Nicht gemessen:** In diesem Track wurde nichts gemessen. Alle Zahlen zu Latenz, Tokens und Kapazität sind Rechnungen aus Spec-Zielwerten oder Annahmen und müssen im Local-AI-Spike bestätigt werden.
- **Schweregrade:** *kritisch* = ohne Entscheid nicht implementierbar oder Verletzung einer Leitplanke wahrscheinlich; *hoch* = erhebliche Nacharbeit oder Pilotrisiko; *mittel* = lösbar im Sprint, braucht aber eine Festlegung; *niedrig* = Detail.
- **IDs:** `GAP-B01` … `GAP-B36`. Ticket- und ADR-Vorschläge sind vorläufig; endgültige Nummern vergibt der Integrator.
- Alle Beispiele sind synthetisch («Demo Person», `demo@example.test`).

## 2. Kurzfazit

1. Die Spezifikation ist bei den Sicherheitsinvarianten klar, bei den **Folgen dieser Invarianten für die Nutzung** aber lückenhaft. Die drei grössten Lücken betreffen das Produkt selbst: das Verhalten von Platzhaltern über mehrere Chat-Runden (GAP-B01), die Verwertbarkeit einer Antwort mit Platzhaltern ohne Legende (GAP-B04) und die fehlende technische Definition des «freigegebenen Low-Risk-Anwendungsfalls», von dem abhängt, ob normale Texte überhaupt passieren (GAP-B08).
2. Mehrere Zielwerte sind nur für einen Punkt definiert, der nicht dem zulässigen Bereich entspricht: Latenzziel bei 2 KiB, zulässige Payload 64 KiB (GAP-B14); Verfügbarkeitsziel 99.5 % ohne Definition, ob fail-closed-Sperren als Ausfall zählen (GAP-B16).
3. Für Fehlerpfade nach dem Versand (Timeout, Output-Block, Auditabschlussfehler) ist die Sicherheitsreaktion definiert, nicht aber, was der Client erfährt, was abgerechnet wird und wie der Zustand später rekonstruiert wird (GAP-B07, B18, B32, B33).
4. Die Roadmap legt das grösste technische Risiko (Klassifizierer-Qualität und -Latenz) in Woche 5–6 hinter eine lineare Abhängigkeitskette und plant den Benchmark-Datensatz nicht als eigene Arbeit ein (GAP-B34).

## 3. Szenario-Walkthroughs

### S1 — Webchat mit mehreren Runden

**Ablauf.** Runde 1: Die Nutzerin schreibt «Formuliere eine Absage an Demo Person (demo@example.test).» Das Gateway sendet `[PERSON_1]`/`[EMAIL_1]` an den Provider und gibt die Antwort mit Platzhaltern zurück (Master v0.2 §03 Transformation, §06 Data Plane). Der Browser hält den Verlauf nur im RAM (§07 User Journey): eigene Nachricht im Original, Antwort mit Platzhaltern. Runde 2: Der Client sendet den ganzen Verlauf erneut; «Alle Texte inkl. Verlauf werden geprüft» (§06), Platzhalter gelten «pro Request», es gibt «kein persistentes Mapping» (§03).

```mermaid
sequenceDiagram
  autonumber
  participant B as Browser (Verlauf im RAM)
  participant G as Gateway
  participant K as Klassifizierer lokal
  participant P as Provider
  Note over B,P: Runde 1
  B->>G: user1 im Original (Demo Person)
  G->>K: classify user1
  K-->>G: PERSON Demo Person
  G->>P: user1 transformiert (PERSON_1)
  P-->>G: Antwort mit PERSON_1
  G-->>B: assistant1 mit PERSON_1, ohne Mapping
  Note over B,P: Runde 2
  B->>G: user1 Original, assistant1 mit PERSON_1, user2 Original (neue Person)
  G->>K: classify gesamter Verlauf
  K-->>G: Treffermenge kann von Runde 1 abweichen
  Note over G: Nummerierung neu ab 1. Ist PERSON_1 in assistant1 noch dieselbe Person?
  G->>P: Verlauf mit neu vergebenen Platzhaltern
```

**Stellen ohne definierte Regel.**
- Nummerierungsregel (Reihenfolge des ersten Auftretens? über Nachrichten hinweg?) und ob der Verlauf als Ganzes oder je Nachricht klassifiziert wird (§02 Schritt 4 sagt nur «alle texttragenden Clientfelder»).
- Was mit `[PERSON_1]` in der vom Client zurückgesendeten Assistant-Nachricht geschieht: «bekannter Platzhalter» oder «nutzereigener Platzhalter», der zu «neutralisieren» ist (§03 Transformation)? Das Gateway kann ohne Zustand nicht beweisen, dass der Text von ihm stammt.
- Was «gleiche Entität» bedeutet («Demo Person», «Frau Person», «Demo Persons Vertrag»).
- Verhalten, wenn die Klassifizierung desselben Verlaufs in Runde 2 anders ausfällt als in Runde 1 (anderer Treffer, andere Reihenfolge, Policy- oder Modellwechsel dazwischen).
- Wie die Nutzerin erfährt, wer `[PERSON_1]` ist: Die Antwort enthält «keine Rohwerte» (§06), der transformierte Prompt wird nur von der Vorschau geliefert.
- Verhalten, wenn ein früher akzeptierter Verlauf in Runde 5 gesperrt wird: Welche Nachricht war es? Kann die Nutzerin sie entfernen?

**Befunde.** Verschiebt sich die Treffermenge zwischen zwei Runden um einen einzigen Eintrag (ein zusätzlicher Fehltreffer weiter vorne genügt), zeigt `[PERSON_1]` in der alten Antwort auf eine andere Person als `[PERSON_1]` im neu transformierten Verlauf. Das Modell schreibt dann Aussagen der falschen Person zu, ohne dass Gateway oder Nutzerin es bemerken. Das ist ein Integritätsfehler mit Personenbezug, kein Komfortproblem → **GAP-B01, B02, B03**. Ohne Legende muss die Nutzerin Platzhalter von Hand zurückschreiben → **GAP-B04**. Der Prüfaufwand wächst mit jeder Runde, weil der ganze Verlauf neu klassifiziert wird. Ein inhaltsbezogener Ergebnis-Cache über Requests hinweg ist nach dem Wortlaut nicht vorgesehen und nur schwer zulässig auszugestalten (Leitplanken: keine Rohtexte in Caches; §08: keine persistenten Prompt-/KV-Caches am Inferenzprozess; T18: keine Wiederverwendung von History/Cache zwischen Actor- oder Tenant-Kontexten; §04 schliesst Prompt-Hashes im Audit aus) → **GAP-B15**. Hinzu kommt eine Asymmetrie: Eine Assistant-Antwort, die den Output-Filter bestanden hat, wird in der nächsten Runde als Eingabe nach der Eingangs-Policy erneut geprüft. Ist die Ausgangsprüfung milder als die Eingangsprüfung (vgl. GAP-B21), sperrt oder verändert das Gateway in Runde n+1 einen Text, den es in Runde n selbst freigegeben hat → **GAP-B05, B21**. Gesperrter Verlauf und Abweichung Vorschau/Versand → **GAP-B05**.

### S2 — Entwickler integriert ein OpenAI-SDK

**Ablauf.** Ein Entwickler setzt `base_url` auf das Gateway, verwendet einen Service-Key und ruft das SDK wie gewohnt auf.

**Stellen ohne definierte Regel und Reibungspunkte.**
- Die aktuelle SDK-Dokumentation führt die Responses API als primäre Schnittstelle (Q1). Wer dem README folgt, ruft `POST /v1/responses` auf; das Gateway kennt nur `POST /v1/chat/completions` (§06).
- Viele Integrationen senden eine `system`-Nachricht (Annahme aus üblichen SDK-Beispielen, nicht gezählt); die Spec lehnt sie ab («kein clientseitiger system/developer-Role im MVP», §06). Der naheliegende Workaround ist, den Systemtext in die User-Nachricht zu kopieren. Die Spec begründet die Sperre nicht. Ein möglicher Grund: Eine Client-Systemnachricht hätte beim Provider denselben Rang wie die serverseitig ausgewählte Systemvorlage und könnte deren Vorgaben (z. B. Bindung an einen Anwendungsfall, Umgang mit Platzhaltern) leichter übersteuern als Nutzertext. Eine Sicherheitsgrenze ist das nicht (§03 Output: Prompt-Injection-Signale sind «keine Sicherheitsgrenze»), aber auch nicht ohne Wirkung.
- «Unbekannte Parameter ablehnen» (§06): Die Spec nennt nur `model`, `messages`, `max_tokens`, `stream`. Offen sind `temperature`, `top_p`, `stop`, `n`, `seed`, `user`, `metadata`, `store`, `max_completion_tokens` sowie `content` als Liste von Textteilen. `max_tokens` ist im SDK als veraltet markiert und mit bestimmten Modellen nicht kompatibel (Q3); der Provideradapter muss also umsetzen.
- Fehlerverhalten: Das SDK wiederholt standardmässig zweimal bei Verbindungsfehlern, 408, 409, 429 und allen Status ≥ 500 (Q1). `502 PROVIDER_ERROR` und `504 PROVIDER_TIMEOUT` lösen damit ohne Zutun des Entwicklers bis zu drei Providerversuche aus (ein Erstversuch plus zwei Wiederholungen), auch nach «unklarem Providerzustand» (§06 Fehlervertrag). `503 PRIVACY_UNAVAILABLE` vor dem Versand erzeugt keine Providerkosten, verdreifacht aber die Last auf einem ohnehin überlasteten Klassifizierer; wird 503 auch für Fehler der Ausgangsprüfung verwendet (nicht geregelt), entstehen auch dort Mehrfachversände. Das Standard-Timeout des SDK beträgt 10 Minuten (Q1); ein Gesamt-Timeout des Gateways ist nicht definiert.
- `403` steht sowohl für `FORBIDDEN` als auch für `POLICY_BLOCKED`; im SDK ist beides dieselbe Ausnahmeklasse (Q1). Für Output-Sperre, Budgetgrenze, überlasteten Klassifizierer, nicht unterstützte Sprache und Auditfehler gibt es keinen eigenen Code; ob sie unter `POLICY_BLOCKED`, `RATE_LIMITED` oder `PRIVACY_UNAVAILABLE` fallen, sagt die Spec nicht. Die Fehlerantwort enthält keine Kategorien, obwohl der Webchat sie anzeigen soll (§07 Schritt 3).
- Die Anwendung erhält Text mit Platzhaltern und kann ihn nicht zurückführen; für maschinelle Weiterverarbeitung (z. B. Zusammenfassung zurück ins Quellsystem) ist das Ergebnis so nicht brauchbar.

**Befunde.** Die «begrenzte OpenAI-kompatible» Schnittstelle (§06) braucht ein explizites Kompatibilitätsprofil und einen vollständigen Fehlervertrag mit Retry-Semantik → **GAP-B06, B07, B09**. Nutzbarkeit für API-Konsumenten → **GAP-B04**. Auswahl von Systemvorlage und Anwendungsfall → **GAP-B08**.

### S3 — Policy-Änderung oder Rollback während laufender Requests

**Ablauf.** Request R1 lädt in Schritt 3 die Momentaufnahme v7 (§02). Während Klassifizierung und Provideraufruf laufen, aktiviert ein Admin v8, sperrt eine Route oder widerruft einen Schlüssel («sofortiger Widerruf», §04 Auth und Schlüssel; «betroffene Route abschalten», §04 Incident Response).

**Stellen ohne definierte Regel.**
- T09 verlangt eine «konsistente Policy-Version» je Request. Für Notabschaltungen heisst das: Bereits laufende Requests senden noch bis zum Timeout weiter. Ob ein Kill-Switch unmittelbar vor dem Verbindungsaufbau erneut geprüft wird («Providervertrag und Modellroute aktiv prüfen», §02 Schritt 6 — gegen Momentaufnahme oder gegen Live-Zustand?), ist offen.
- Propagationszeit einer Aktivierung über mehrere Instanzen und Caches; Bedeutung von `active_from` in der Zukunft (§05 `policy_activations`).
- «Vier-Augen-Prinzip für produktive Lockerungen» (§03 Policy-Format) setzt einen deterministischen Vergleich «v8 lockerer als v7?» voraus. Für gemischte Änderungen (eine Regel strenger, eine lockerer), höhere Schwellen, neue Sprache oder neuen Anwendungsfall ist er nicht definiert.
- «Rollback als neue Aktivierung» (§07 Policy Editor): Ein Rollback auf eine ältere, lockerere Version ist selbst eine Lockerung. Sperrt eine fehlerhafte neue Policy den Betrieb, braucht der Rollback zwei Personen; ein KMU mit einem einzigen Policy-Admin ist blockiert.
- `scope_id` (§05): Welche Scopes gibt es (Mandant, Team, Route, Servicekonto) und welcher gewinnt?
- Erhöht die Plattform ihr Minimum, ändert sich das effektive Verhalten bestehender Mandanten-Policies, ohne dass sich deren `policy_version` ändert.

**Befunde.** → **GAP-B10, B11, B12**. Für den Webchat gilt zusätzlich: Ein Policy-Wechsel mitten im Gespräch bewertet den ganzen Verlauf neu (S1) → **GAP-B05**.

### S4 — Klassifizierer überlastet oder langsam

**Ablauf.** Zehn Nutzer senden gleichzeitig; ein Servicekonto schickt zusätzlich 64-KiB-Dokumente in einer Schleife.

**Rechnung aus Spec-Werten (Annahmen, nicht gemessen).**
- Zulässig sind 64 KiB (§02 Schritt 1, §06); das Latenzziel p95 ≤ 5 s gilt für 2 KiB «bei geringer Parallelität» (§08 Initiale technische Ziele). Dazwischen liegt Faktor 32, für den kein Ziel existiert.
- 64 KiB entsprechen bei 3–4 Bytes pro Token (Annahme, modellabhängig) grob 16 000–22 000 Eingabetokens plus Systemprompt plus Ausgabe-JSON. Ollama setzt die Kontextlänge laut Dokumentation standardmässig nach VRAM: unter 24 GiB 4k, 24–48 GiB 32k, ab 48 GiB 256k (Q4); die FAQ derselben Dokumentation nennt dagegen pauschal 4096 Tokens (Q5). Die in der Spec genannte Entwicklungsmaschine (24 GB VRAM, §03) liegt genau auf der Grenze. Der Wert muss deshalb ausdrücklich gesetzt und am laufenden Modell kontrolliert werden. Mit 4k Kontext passt bereits ein Text von etwa 9–12 KiB nicht mehr vollständig hinein (Rechnung: 4096 Tokens abzüglich je rund 500 Tokens für Systemprompt und Ausgabe-JSON ergibt rund 3100 Tokens, mal 3–4 Bytes; alle drei Grössen sind Annahmen) — und muss gemäss Spec gesperrt werden («bei Überlänge oder Trunkierung blockieren», §03 Verarbeitungsstrategie). Wie die Laufzeit auf einen zu langen Prompt reagiert (Fehler oder stilles Kürzen), beschreibt die API-Referenz für `/api/chat` und `/api/generate` nicht (Q9); das Verhalten ist UNVERIFIZIERT (Modellwissen: stilles Kürzen) und im Spike zu prüfen. Die Antwort enthält `prompt_eval_count` (Q9); ob sich damit eine Kürzung zuverlässig erkennen lässt, ist ebenfalls zu messen. Die Kandidaten haben laut Modellbibliothek 256K (qwen3:4b) bzw. 40K (qwen3:8b) Kontext (Q7); der Engpass ist Konfiguration und VRAM, denn parallele Verarbeitung vervielfacht den Kontextspeicher (Q5).
- Ein Request braucht zwei bis drei Klassifizierungsaufrufe: Eingabe, je nach Auslegung den «unabhängigen» Egress-Recheck (§02 Schritt 5) und die Ausgabe (§03 Verarbeitungsstrategie Punkt 6); die Vorschau ist ein weiterer. Die Spec lässt offen, ob die 5 s für die «vollständige lokale Privacy-Prüfung» einen einzelnen Lauf oder alle Läufe eines Requests meinen. Rechnet man vorsichtig mit 5 s je Aufruf (das ist der p95-Zielwert, nicht der Mittelwert), bindet ein Request 10–15 s Inferenzzeit; ein Inferenzslot schafft so in der Grössenordnung 4–6 Requests pro Minute bei 2-KiB-Texten. Das ist eine Grobrechnung zur Einordnung, kein Kapazitätswert. Ollama verarbeitet ohne explizite Einstellung einen Request pro Modell gleichzeitig (Q5).

**Stellen ohne definierte Regel.**
- Chunking für Texte über dem Kontextfenster (Fensterung, Überlappung, Entitäten an Fenstergrenzen, konsistente Platzhalter über Fenster).
- Entitätenreiche Texte (Adresslisten, Tabellen): Das Ausgabe-JSON des Klassifizierers überschreitet das Outputlimit → Sperre. Welche Fehlermeldung erhält der Nutzer?
- Verhalten bei voller Warteschlange («bounded queue und Timeouts», §08 Local AI Deployment): 503 oder 429, mit `Retry-After`? Konkrete Timeoutwerte fehlen. Ollama antwortet bei Überlast selbst mit 503 (Q5).
- Fairness zwischen Mandanten und zwischen Webchat und Batch-API am Klassifizierer.
- Kaltstart: Ollama entlädt Modelle standardmässig nach 5 Minuten Leerlauf (Q5). Ohne Gegenmassnahme läuft der erste Request nach einer Pause in den Ladevorgang und damit in Timeout und Sperre. `/health/ready` (§06) sagt nichts über «Modell geladen».
- Zählt ein fail-closed-503 wegen Überlast als Ausfall im Sinn der 99.5 % (§08)?

**Befunde.** → **GAP-B14, B15, B16**; für On-Prem mit lokalem Generationsmodell auf derselben GPU → **GAP-B17**.

### S5 — Provider-Ausfall, Timeout, unklarer Zustand, Doppelabrechnung

**Ablauf.** (a) Verbindungsaufbau scheitert; (b) Anfrage gesendet, keine Antwort bis Timeout; (c) Provider antwortet 429; (d) 5xx; (e) 200 mit leerem Inhalt oder `finish_reason` ungleich `stop`.

**Stellen ohne definierte Regel.**
- «Eindeutig nicht gesendete Requests» (§06 Fehlervertrag): Bei wiederverwendeten Verbindungen ist ein Abbruch beim Schreiben nicht eindeutig. Die Abgrenzung fehlt.
- Timeoutwerte (Connect, Read, Gesamt). Ohne Streaming kann das Gateway «langsam» nicht von «hängt» unterscheiden. Ob Streaming **zwischen Provider und Gateway** bei vollständiger Pufferung erlaubt ist, lässt §02 Schritt 7 («kein Streaming») offen; §03 Output verbietet nur das Streamen ungeprüfter Teile an den Client.
- Provider-429: als `429 RATE_LIMITED` (mit welchem `Retry-After`?) oder als `502`? Beides löst im SDK Wiederholungen aus (Q1).
- Circuit Breaker (§04 DoS/Kosten): Schwelle, Geltungsbereich (Route, Mandant, Provider über Mandanten hinweg), Probe-Request im Halboffen-Zustand (kostet Geld).
- Kein automatischer Fallback und «kein automatischer Regionswechsel» (§02 Schritt 6): Ein Providerausfall ist für den Mandanten ein Produktausfall. Ob ein Admin im Ereignisfall den Alias auf eine zweite freigegebene Route umhängen darf und ob das eine «Lockerung» ist, ist nicht geregelt.
- Doppelabrechnung wird nur «dokumentiert» (§06). Ist das Client-Timeout kürzer als das Gateway-Timeout, entstehen zwei bezahlte Aufrufe, von denen einer verworfen wird.
- Providerfehlertexte dürfen nicht weitergereicht werden (§02 Schritt 7) und können Teile des Prompts enthalten (Annahme); damit fehlt dem Betrieb jede Ursacheninformation. Eine Provider-Request-ID steht nicht auf der Audit-Allowlist (§04 Audit und Fehler).

**Befunde.** → **GAP-B18, B19, B20**; Budgetwirkung unbekannter Usage → **GAP-B32**.

### S6 — Output-Filter trifft legitime Antwortinhalte

**Ablauf.** (a) «Wer hat dieses Verfahren entwickelt?» — die Antwort nennt eine historische Persönlichkeit. (b) «Erstelle einen Musterbrief mit Beispieladresse.» (c) Code-Frage — die Antwort enthält UUIDs, Hashwerte oder einen Beispiel-Token. (d) Zusammenfassung — das Modell wiederholt einen Namen, der am Eingang nicht erkannt wurde.

**Stellen ohne definierte Regel.**
- «Neue sensible Daten blockieren oder redigieren» (§03 Output): Welche Aktion je Klasse? Das Policy-Format kennt nur `output_mode: enforce`. PSEUDONYMIZE am Ausgang würde einen modellgenerierten Namen zu `[PERSON_3]` machen, den niemand zuordnen kann.
- «Neu» gegenüber was? Dafür braucht der Output-Filter die Menge der am Eingang gesehenen Werte (flüchtig im RAM, zulässig), und es braucht eine Regel für erlaubte, nicht transformierte Eingangswerte.
- Erfindet das Modell `[PERSON_7]`, ist das kein «bekannter Platzhalter»: sperren oder neutralisieren? Dasselbe gilt für abgewandelte Platzhalter, die Modelle erfahrungsgemäss erzeugen (Annahme, im Spike zu belegen): andere Schreibweise (`[Person_1]`, `PERSON_1`), angehängte Endung (`[PERSON_1]s`), bei Übersetzungen ein übersetzter Typname. Ein Format, das solche Varianten erkennt, ist nicht festgelegt.
- Abgeschnittene Antwort (`finish_reason` ungleich `stop`, etwa wegen `max_tokens`): weitergeben oder sperren? Ein am Ende angeschnittener Wert (halbe IBAN, halber Schlüssel) besteht keine Prüfziffer- oder Längenregel und wird nicht erkannt.
- Schutzrichtung: Im Webchat geht die Antwort an denselben Nutzer desselben Mandanten. Dort ist der Nutzen der PERSON-Erkennung am Ausgang gering, die Fehlblockade teuer (Antwort ist bezahlt und wird verworfen; `Fail closed`, §03). Für API-Integrationen gilt das nicht ohne Weiteres: Die Anwendung kann die Antwort an Dritte weitergeben. Zudem verlangen §04 (PII-Leak: «Outputprüfung») und T04 («Output enthält neue sensible Daten» → «Block/Redaction») die Durchsetzung ausdrücklich.
- Die Entropieheuristik für Secrets (§03 Detektion) trifft in Code regelmässig auf harmlose Zeichenketten (Annahme, im Benchmark zu belegen).
- `HIGH_RISK` mit Startschwelle 0.35 und `uncertain: block` (§03 Policy-Format): Alltagstexte wie eine Krankmeldung sind fachlich korrekt Gesundheitsdaten und werden gesperrt. Es gibt kein Abnahmekriterium, wie viele legitime Anfragen gesperrt werden dürfen.

**Befunde.** → **GAP-B21, B22**; Schwellen ohne Konfidenzquelle → **GAP-B13**.

### S7 — Mehrsprachige und sehr kurze Texte, Code, Tabellen

**Ablauf.** Folgenachrichten «kürzer», «ok», «Merci»; Mundart («Chasch mer das churz zämefasse?»); deutscher Text mit englischen Fachbegriffen und zitiertem französischem Absatz; Stacktrace; CSV mit 200 Zeilen; Auftrag «Übersetze diese italienische E-Mail».

**Stellen ohne definierte Regel.**
- Welche Komponente die Sprache bestimmt: Der Stack (§02) nennt keine, das Klassifizierer-Schema (§03) hat kein Sprachfeld.
- Granularität: je Request, je Nachricht, je Absatz? Mindestlänge? Mehrere verbreitete Bibliotheken liefern auf sehr kurzen Texten keine brauchbaren Ergebnisse; wird ein Mindestabstand zwischen den Sprachen verlangt, lautet das Ergebnis dort meist «nicht bestimmbar» (Q6). Die als Beleg zitierte Bibliothek beansprucht für sich selbst brauchbare Ergebnisse auch auf einzelnen Wörtern (Herstellerangabe in Q6, von uns nicht gemessen); für ein Sicherheits-Gate ist die Fehlerquote auf Kurztexten in jedem Fall zu messen. Mit `unknown_language: block` (§03 Policy-Format) wäre «ok» bei unbestimmbarem Ergebnis eine Sperre.
- Code, Logs und Tabellen haben keine natürliche Sprache. Sie sind typischer Inhalt der Persona «Entwickler» (§01).
- Dieselben Inhalte treffen am Eingang auf die Regel «bei nicht sicher analysierbaren kodierten Inhalten sperren» und auf die Entropieheuristik des Secret-Scanners (§03 Detektion): Commit-Kennungen, Hashwerte, UUIDs und Base64-Fragmente in Stacktraces oder Konfigurationsdateien sind «kodierte Inhalte», ohne sensibel zu sein (Annahme zur Häufigkeit, im Benchmark zu belegen). Ab wann ein Inhalt als «sicher analysierbar» gilt, ist nicht definiert.
- Der Kernanwendungsfall «übersetzen» (§01 Personas) ist mit `supported_languages: [de, en, fr]` auf diese drei Sprachen als Quelle **und** Ziel begrenzt, denn auch die Ausgabe muss prüfbar sein («Sprache unbekannt … kein ungeprüfter … Output», §03 Fail closed). Das steht nirgends ausdrücklich.
- Mundart: nicht erwähnt; Verhalten von Spracherkennung und Klassifizierer unbekannt (Annahme: instabil).

**Befunde.** → **GAP-B23**; Benchmark-Strata für reale Textformen fehlen → **GAP-B24**; Tabellen mit vielen Entitäten → **GAP-B14**.

### S8 — Mandanten-Offboarding und Löschung

**Ablauf.** Vertrag endet → Zugang sofort widerrufen → `deletion_jobs` löscht Mandantendaten «gemäss Vertrag und Legal Holds», Bestätigung wird dokumentiert (§05 Retention).

**Stellen ohne definierte Regel.**
- Audit ist append-only, die Schreibrolle hat kein DELETE (§05 Tenant Enforcement); Exporte liegen in einem «getrennten kontrollierten Speicher» mit «Integritätscheck» (§04 Audit Tampering). Wie werden Mandantenereignisse dort gelöscht, ohne die Integritätsprüfung anderer Mandanten zu brechen? Dieselbe Frage stellt die reguläre 90-Tage-Retention.
- «Restore mit erneuter Anwendung von Löschaufträgen» (§05): `deletion_jobs` liegt in derselben Datenbank und trägt `tenant_id`. Nach einem Restore auf einen Stand vor dem Auftrag existiert der Auftrag nicht mehr.
- Die Löschbestätigung muss die Löschung überleben: Welche Minimaldaten bleiben?
- Legal Hold: kein Feld, keine Tabelle. Abrechnungsdaten «separat nach gesetzlichen Pflichten»: Übergabe von `usage_daily` vor der Löschung ist nicht beschrieben.
- Weitere Datenorte: Secret Store, Zähler, Metriken mit Mandanten-Label im Monitoring, IdP-Konfiguration, Supportvorgänge.
- Backups laufen 30 Tage weiter: Die Löschung ist frühestens dann vollständig.
- Einzelperson verlässt den Mandanten oder verlangt Auskunft (§09 Kundendokumentation): Der «pseudonyme actor_id» muss auflösbar sein; wer das darf, ist offen.

**Befunde.** → **GAP-B25, B26, B27**.

### S9 — On-Prem offline: Installation, Modell-Update, Lizenz

**Ablauf.** Ein KMU installiert die isolierte Single-Tenant-Variante ohne Internet (§08 Variante B; T15).

**Stellen ohne definierte Regel.**
- Lieferumfang: Images, Modellartefakte (2.5 GB bzw. 5.2 GB für die Standard-Tags der Kandidaten, Q7), Signaturen, SBOM — und wie die Signaturprüfung offline funktioniert (Vertrauensanker).
- Modellimport ohne Download: Ollama kann lokale GGUF-Dateien per Modelfile importieren (Q8). Wie der gepinnte «Digest» (§03 Detector-Port) dabei geprüft wird und wer das beim Kunden ausführt, ist offen.
- Referenzhardware: Die Spec nennt nur die Entwicklungsmaschine. Ob ein KMU einen GPU-Server stellen muss und ob CPU-Betrieb das Latenzziel erreicht, ist unbekannt.
- IdP: «kundeneigener IdP» (§08) bei gleichzeitigem Verbot eigener Passwortauthentisierung (§02 Stack). Nutzt der Kunde einen Cloud-IdP, ist «vollständig isoliert» (P09) nicht erreichbar.
- KMS (§04 Auth und Schlüssel) ohne Cloud-Dienst.
- Lizenz «ohne Lizenz-Heartbeat» (§08): Wie wird die Laufzeit durchgesetzt, und was passiert bei Ablauf — Sperre (Betriebsunterbruch) oder Warnung?
- Updates ohne Telemetrie: Sicherheitspatches, neue Secret-Muster, Modellwechsel; Benachrichtigung über Schwachstellen; Support ohne Fernzugriff und ohne Rohtexte.
- Scope: P09 ist «Must», ADR-008 «vor Build», T15 Release Gate «für on-prem»; die Roadmap (§11) enthält kein On-Prem-Ticket und nennt «On-prem-Hardening» erst in R1.1.

**Befunde.** → **GAP-B28, B29, B17**.

### S10 — Sicherheitsvorfall ohne Rohtexte

**Ablauf.** Ein Kunde meldet, ein Text mit Kundendaten sei unverändert durchgelassen worden; oder ein Regelfehler hat zwei Wochen lang eine IBAN-Schreibweise nicht erkannt.

**Stellen ohne definierte Regel.**
- «Umfang und Empfänger ermitteln» (§04 Incident Response): Der Empfänger (Route) ist aus Metadaten bestimmbar, der Umfang nicht. Ein nicht erkannter Inhalt hat per Definition `category_counts` ohne Treffer. Als Umfang bleibt nur «alle Requests auf Route X im Zeitraum Y».
- Wie ein Erkennungsrückgang im Betrieb überhaupt bemerkt wird: «regelmässige Wirksamkeitstests» (§09 TOM) sind nicht als Betriebsanforderung ausgeführt.
- Reproduktion: Ohne Eingabetext ist ein Fehler nicht nachstellbar; der Nutzer darf den Text nicht in ein Supportwerkzeug geben (Leitplanken).
- Die Audit-Allowlist (§04) enthält `action`, `status` und die Kategorienzählung. Damit ist bei einer Policy-Sperre die Kategorie erkennbar, nicht aber Detektorquelle (Regel/LLM), Regel-ID oder Modell-/Prompt-Version. Für technische Sperren (Timeout, Schemafehler, Sprache, Überlänge) gibt es höchstens das nicht näher definierte Feld `status`. Eine Häufung von Sperren ist damit nur grob analysierbar.
- Beweissicherung («Metadaten sichern») gegen 90-Tage-Retention; ein Vorfall, der später entdeckt wird, hat keine Metadaten mehr.
- Löschersuchen an den Provider: ohne gespeicherte Provider-Request-ID nicht adressierbar.
- Erreichbarkeit: RTO ≤ 4 h (§08) und «Kunden unverzüglich informieren» mit zwei Entwicklern (§11).

**Befunde.** → **GAP-B30, B31, B20, B35**.

### S11 — Budget- und Quotenlimits ohne Usage vom Provider

**Ablauf.** Ein Mandant hat ein Monatsbudget. Ein Teil der Antworten kommt ohne `usage` («Usage nur wenn Provider liefert», §06), ein Teil endet im Timeout, ein Teil wird am Ausgang gesperrt.

**Stellen ohne definierte Regel.**
- Einheit (Requests, Tokens, Geldbetrag), Geltungsbereich (Mandant, Team, Servicekonto), Periode, Tagesgrenze (UTC oder Ortszeit), harte Sperre oder Warnung, Fehlercode.
- Kostenberechnung: `usage_daily.estimated_cost_minor` (§05) braucht Preise je Route und einen Wechselkurs; beides fehlt im Datenmodell.
- Ohne `usage`: eigene Tokenschätzung nötig; für proprietäre Modelle gibt es offline keinen exakten Tokenizer (Annahme).
- «Limits atomar» bei parallelen Requests (T11), obwohl die Kosten erst nach der Antwort bekannt sind.
- Timeout nach Versand: Kosten unbekannt. Output-Block: Kosten real, Nutzen null.
- Zähler im «Redis-kompatiblen Dienst» (§02 Stack): Verlust setzt Limits zurück; fällt der Dienst aus, ist unklar, ob gesperrt wird.
- Lokale Klassifizierung und Vorschau verbrauchen GPU-Zeit, erscheinen aber in keinem Budget.

**Befunde.** → **GAP-B32, B27, B36**.

### S12 — Auditabschluss schlägt nach Versand fehl

**Ablauf.** Start-Ereignis geschrieben, Provider hat geantwortet, Output-Filter bestanden, Schreiben des Abschlussereignisses scheitert. Die Spec verlangt: Antwort nicht freigeben, Alarm, Start-Ereignis zur Rekonstruktion (§04 Audit und Fehler, T14).

**Stellen ohne definierte Regel.**
- Zeitpunkt des Start-Ereignisses (bei Eingang oder unmittelbar vor dem Versand?). Davon hängt ab, ob ein verwaister Start «nie gesendet» oder «gesendet, Ausgang unbekannt» bedeutet. Ein Prozessabsturz erzeugt dasselbe Bild wie ein Auditfehler.
- Wiederholversuche für das Abschlussereignis (wie lange wird die Antwort im RAM gehalten?) und der Fehlercode an den Client.
- Folgewirkung: Der Client wiederholt, der Provider wird erneut bezahlt, die Antwort erneut verworfen.
- Wer verwaiste Starts abschliesst — die Schreibrolle hat kein UPDATE (§05).
- Rolling Deployments: Ohne definierte Drain-Zeit erzeugt jedes Deployment verwaiste Starts, verlorene bezahlte Antworten und Alarme.
- Usage-Verbuchung, wenn der Abschluss fehlt.
- RPO ≤ 24 h (§08): Nach einem Restore können bis zu 24 Stunden Auditereignisse zu real erfolgten Versänden fehlen.

**Befunde.** → **GAP-B33, B27**.

```mermaid
stateDiagram-v2
  [*] --> received
  received --> blocked: Policy-Block oder technischer Block vor Versand
  received --> egress_intent: Ereignis vor Verbindungsaufbau
  egress_intent --> provider_done: Antwort oder eindeutiger Providerfehler
  egress_intent --> unknown: Timeout, Absturz, Verbindungsabbruch
  provider_done --> released: Abschluss geschrieben, Antwort freigegeben
  provider_done --> withheld: Output-Block oder Providerfehler, Abschluss geschrieben
  provider_done --> unknown: Abschluss nicht schreibbar, Antwort verworfen, Alarm
  unknown --> reconciled: Abgleichjob schreibt Folgeereignis
  blocked --> [*]
  released --> [*]
  withheld --> [*]
  reconciled --> [*]
```

*Vorschlag für ein ereignisbasiertes Zustandsmodell (zu GAP-B33). Jeder Übergang ist ein neues Ereignis, kein UPDATE. `unknown` ist kein geschriebenes Ereignis, sondern das Fehlen eines Folgeereignisses nach Ablauf der Frist: Ein Abschluss, der nicht geschrieben werden kann, lässt sich in diesem Moment auch nicht als «zurückgehalten» protokollieren und wird erst durch den Abgleichjob sichtbar.*

## 4. Befundübersicht

Entscheider: T = Team (ADR), A = Auftraggeber, R = Recht/Datenschutz. Spec-Zitate, Auswirkung, Optionen, Empfehlung und Backlog-Folge stehen in Abschnitt 5.

| ID | Schweregrad | Kategorie | Befund | Szenario | Entscheider |
|---|---|---|---|---|---|
| GAP-B01 | kritisch | Konversation | Platzhalter über Runden nicht stabil definiert | S1 | T, A |
| GAP-B02 | hoch | Konversation | «Neutralisieren» undefiniert; Verlauf nicht authentisierbar | S1 | T |
| GAP-B03 | mittel | Transformation | Entitätsgleichheit und einheitliches `[REDACTED]` | S1 | T |
| GAP-B04 | kritisch | Nutzbarkeit | Antwort mit Platzhaltern ohne Legende oder Rückführung | S1, S2 | A, R |
| GAP-B05 | mittel | UX | Vorschau ≠ Versand; gesperrter Verlauf; Verlust bei Reload | S1, S3 | T |
| GAP-B06 | hoch | API | Kompatibilitätsprofil fehlt | S2 | T, A |
| GAP-B07 | hoch | API | Fehlervertrag unvollständig; SDK wiederholt automatisch | S2, S5 | T |
| GAP-B08 | kritisch | Policy | Low-Risk-Anwendungsfall, UNKNOWN und Systemvorlage nicht operationalisiert | S2, S6 | A, T |
| GAP-B09 | mittel | API/Betrieb | Gesamt-Deadline, Timeouts, Client-Abbruch | S2, S4 | T |
| GAP-B10 | hoch | Policy | Wirkung von Änderungen auf laufende Requests; Kill-Switch | S3 | T |
| GAP-B11 | hoch | Policy | «Lockerung» nicht berechenbar; Rollback-Blockade; Scope-Vorrang | S3 | T, A |
| GAP-B12 | hoch | Nachvollziehbarkeit | Entscheidkontext unvollständig; Klassifizierer nicht deterministisch | S3 | T |
| GAP-B13 | hoch | Policy/Detektion | Schwellen ohne Konfidenzquelle | S6 | T |
| GAP-B14 | kritisch | Kapazität | Langtexte: 64 KiB, Kontextfenster, Chunking, Latenzziel nur bei 2 KiB | S4, S7 | T, A |
| GAP-B15 | hoch | Kapazität | Aufrufe je Request, Queue, Fairness, Kaltstart, Egress-Recheck | S1, S4 | T |
| GAP-B16 | kritisch | Verfügbarkeit | 99.5 % unter fail-closed nicht definiert; Einzelausfallpunkte | S4 | A, T |
| GAP-B17 | mittel | On-Prem/Kapazität | Klassifizierer und Generationsmodell auf einer GPU; lokale Route | S4, S9 | T |
| GAP-B18 | hoch | Provider | «Eindeutig nicht gesendet», Timeouts, 429, Circuit Breaker, manuelles Failover | S5 | T |
| GAP-B19 | mittel | Provider/Kosten | Doppelabrechnung nur dokumentiert | S5 | T, A |
| GAP-B20 | mittel | Diagnose | Providerfehler ohne Ursache; Provider-Request-ID fehlt | S5, S10 | T, R |
| GAP-B21 | hoch | Output | Output-Policy undefiniert | S6 | T, A |
| GAP-B22 | hoch | Akzeptanz | Kein Abnahmekriterium für Fehlblockaden | S6 | A |
| GAP-B23 | hoch | Sprache | Sprach-Gate: Komponente, Kurztexte, Code, Mundart, Übersetzen | S7 | T, A |
| GAP-B24 | mittel | QA | Benchmark ohne reale Textformen; LLM-Tests in CI | S7 | T |
| GAP-B25 | hoch | Datenlebenszyklus | Löschung gegen append-only Audit, Export, Backups | S8 | T, R |
| GAP-B26 | mittel | Datenschutz | `actor_ref`: Auflösung, Auskunft, Überwachungsrisiko | S8 | R, A |
| GAP-B27 | hoch | Betrieb | RPO 24 h gegen Audit und Budget; Zähler nur flüchtig | S8, S11, S12 | T, A |
| GAP-B28 | hoch | On-Prem | MVP-Scope unklar; Offline-Paketierung, IdP, KMS, Hardware | S9 | A, T |
| GAP-B29 | mittel | On-Prem | Lizenz, Updates, Support ohne Heartbeat/Telemetrie | S9 | A |
| GAP-B30 | hoch | Incident | Umfangsermittlung ohne Rohtexte; Wirksamkeitsproben | S10 | T, R |
| GAP-B31 | hoch | Support | Diagnose-Metadaten nicht auf Allowlist; Supportprozess | S10 | T, R |
| GAP-B32 | hoch | Kosten | Budgetsemantik, Schätzung, Preise, Reservation | S5, S11 | A, T |
| GAP-B33 | hoch | Audit | Zustandsmodell, verwaiste Starts, Abschlussfehler, Drain | S12 | T |
| GAP-B34 | hoch | Roadmap | Reihenfolge und Umfang | Abschn. 7 | A, T |
| GAP-B35 | mittel | Roadmap | Team, Bereitschaft, Kompetenzen | S10, Abschn. 7 | A |
| GAP-B36 | niedrig | Kosten | Tagesgrenze, Währung, Kosten von Verbindungstests | S11 | T |

## 5. Befunde im Detail

### 5.1 Konversation, Platzhalter, Nutzbarkeit

#### GAP-B01 — Platzhalter über Runden nicht stabil definiert (kritisch)
- **Spec-Stellen:** Master v0.2 §03 Transformation: «Platzhalter pro Request, gleiche Entität im Request konsistent … Kein persistentes Mapping»; §06 Data Plane: «Alle Texte inkl. Verlauf werden geprüft»; §07 User Journey: «Chat-Verlauf nur im Browser-RAM».
- **Auswirkung:** Weicht die Treffermenge in Runde n+1 ab, zeigen alte und neue Platzhalter gleichen Namens auf verschiedene Personen. Falsche Zuschreibung im Modellkontext, unbemerkt.
- **Lösungsoptionen:** (a) Zustandslose Neuableitung mit fester Regel: Klassifizierung je Nachricht, Nummerierung nach erstem Auftreten in Nachrichtenreihenfolge, Konsistenzwächter (Platzhalter im Assistant-Verlauf müssen in der neu abgeleiteten Menge liegen, sonst Sperre mit eigenem Code); Vertauschungen bleiben damit unerkannt. (b) Clientgehaltenes, vom Gateway versiegeltes Platzhalter-Manifest, das nur schlüsselgebundene Digests je Platzhalter enthält (keine Klartexte, nichts serverseitig gespeichert); das Gateway erzwingt damit stabile Nummern. (c) Client sendet bereits transformierten, MAC-geschützten Verlauf zurück; nur die neue Nachricht wird transformiert; gleiche Person erhält in späteren Runden eine neue Nummer (Aufspaltung statt Verwechslung). (d) Webchat im MVP ohne Verlaufskontext. (e) Stabile, aus Entität und Gesprächs-Nonce abgeleitete Kennungen statt laufender Nummern.
- **Empfehlung:** Im Spike zuerst messen, wie oft identische Eingaben abweichende Treffermengen liefern. (a) als Basisregel für API-Clients festschreiben, für den eigenen Webchat (b) vorsehen. (b) und (e) berühren den Wortlaut «keine Hashes von Namen» (§03) und «keine Prompt-Hashes» (§04) und brauchen deshalb ADR plus Privacy-Freigabe; fällt diese negativ aus, (c). Randbedingungen für den ADR: Ein Manifest nach (b) muss an Mandant, Akteur und Gespräch gebunden und befristet sein, sonst lässt es sich in einem anderen Kontext wiederverwenden. Ein MAC nach (c) ersetzt die Prüfung nicht («Alle Texte inkl. Verlauf werden geprüft», §06) und muss die Policy-Version einschliessen, sonst wirkt eine verschärfte Policy nicht auf früher transformierte Nachrichten.
- **Entscheider:** Team (ADR-Kandidat «Konversations- und Platzhaltermodell»), Auftraggeber/Recht für (b)/(e).
- **Backlog-Folge:** Spike-Messung «Determinismus der Klassifizierung»; neues Ticket vor PRIV-02; T01/T18 um Mehrrunden-Fixtures erweitern.

#### GAP-B02 — «Neutralisieren» undefiniert; Verlauf nicht authentisierbar (hoch)
- **Spec-Stellen:** §03 Transformation: «Kollisionen mit nutzereigenen Platzhaltern erkennen und neutralisieren»; §03 Output: «bekannte Platzhalter sind zulässig».
- **Auswirkung:** Platzhalter in zurückgesendeten Assistant-Nachrichten sind formal «nutzereigen». Werden sie neutralisiert, verliert das Modell den Bezug; werden sie belassen, kann ein Client beliebige Platzhalter einschleusen. Auch die legitime Anweisung «ersetze [PERSON_1] durch die Anrede» ist betroffen.
- **Lösungsoptionen:** (a) Platzhalter in Client-Text gelten als bekannt, wenn sie in der für diesen Request abgeleiteten Menge liegen; alle anderen werden sichtbar maskiert (festes, dokumentiertes Escape-Format). (b) Integritätsschutz der Assistant-Nachrichten per MAC (vgl. GAP-B01 c). (c) Jeder fremde Platzhalter führt zur Sperre.
- **Empfehlung:** (a) mit dokumentiertem Escape-Format; (b), falls GAP-B01 Option (b) oder (c) gewählt wird.
- **Entscheider:** Team.
- **Backlog-Folge:** Regel und Fixtures in PRIV-02; Fehlercode in API-Vertrag.

#### GAP-B03 — Entitätsgleichheit und einheitliches `[REDACTED]` (mittel)
- **Spec-Stellen:** §03 Transformation: «gleiche Entität im Request konsistent»; «REDACT durch `[REDACTED]`».
- **Auswirkung:** Ohne Definition entstehen Aufspaltungen («Demo Person» / «Frau Person») oder Verschmelzungen. Zwei verschiedene IBAN werden beide zu `[REDACTED]`; die Antwort kann sie nicht mehr unterscheiden.
- **Lösungsoptionen:** (a) Gleichheit = exakte Übereinstimmung nach definierter Normalisierung, keine Koreferenz im MVP, dokumentiert. (b) Typisierte, nummerierte Redaktionsmarken (`[IBAN_REDACTED_1]`). (c) Wortlaut belassen.
- **Empfehlung:** (a) und (b); zusätzlich alle exakten Vorkommen eines erkannten Werts im Request ersetzen.
- **Entscheider:** Team.
- **Backlog-Folge:** Präzisierung PRIV-02; Fixtures T01/T02.

#### GAP-B04 — Antwort mit Platzhaltern ohne Legende oder Rückführung (kritisch)
- **Spec-Stellen:** P07: «keine automatische Reidentifikation im MVP»; §06: «keine Rohwerte in der Antwort»; §07: «Platzhalter erklären; keine Wiederherstellung im MVP»; §01 Personas: «möglichst wenig Reibung».
- **Auswirkung:** Bei den Kernanwendungsfällen (umformulieren, übersetzen, zusammenfassen) muss jede Person, Adresse und E-Mail von Hand zurückgeschrieben werden; bei mehreren Personen ist die Zuordnung nur zu erraten. API-Konsumenten können das Ergebnis nicht maschinell verwenden. Hohes Akzeptanzrisiko.
- **Lösungsoptionen:** (a) Wortlaut belassen. (b) Transformierten eigenen Text an denselben Aufrufer zurückgeben (wie die Vorschau), damit der Kontext sichtbar wird. (c) Span-Manifest ohne Rohwerte (Nachrichtenindex, Position, Platzhalter); der Client leitet daraus lokal eine Legende ab. (d) Zusätzlich lokales Einsetzen im Browser auf bewusste Nutzeraktion. (e) Warten auf R2 (Vault).
- **Empfehlung:** (b) und (c) als Änderungsvorschlag für den MVP; (d) als ausdrücklicher Entscheid des Auftraggebers, weil es dem Wortlaut «keine Wiederherstellung» widerspricht, obwohl serverseitig weder Mapping noch Rohwert entsteht. Auch (c) ist kein reiner Team-Entscheid: Aus Manifest und Originaltext entsteht im Client eine Zuordnung Platzhalter → Wert, also ein (flüchtiges, lokales) Mapping. Ob das unter den MVP-Ausschluss «reversible Mappings» (P11, §03 «keine Reidentifikation») fällt, entscheidet der Auftraggeber mit Privacy. (b) ist durch die Vorschau gedeckt, die `transformed_text` bereits zurückgibt (§06). (c) macht die Schnittstelle zu einem Detektionsorakel wie die Vorschau und braucht dieselben Schutzmassnahmen (Scope, Rate-Limit).
- **Entscheider:** Auftraggeber, Recht/Privacy.
- **Backlog-Folge:** Erweiterung API-Vertrag und UI-01; in der Discovery mit der klickbaren Demo testen.

#### GAP-B05 — Vorschau ≠ Versand; gesperrter Verlauf; Verlust bei Reload (mittel)
- **Spec-Stellen:** §06 `privacy/preview`; §07: «Reload löscht Verlauf»; §07: «Zeige Kategorien und verständlichen Hinweis ohne Rohwerte».
- **Auswirkung:** Vorschau und Versand klassifizieren getrennt und können abweichen. Wird ein Verlauf gesperrt, erfährt die Nutzerin nicht, welche Nachricht es war; das Gespräch ist nur per Reload fortsetzbar. Läuft die Session ab, geht die Arbeit verloren.
- **Lösungsoptionen:** (a) Sperrhinweis mit Nachrichtenindex und Kategorie (keine Rohwerte), Nachricht im Client entfernbar. (b) Vorschau ausdrücklich als unverbindlich kennzeichnen. (c) Stilles Erneuern der Session ohne Reload; Warnung vor Verlust.
- **Empfehlung:** (a), (b), (c).
- **Entscheider:** Team (UX).
- **Backlog-Folge:** UI-01-Akzeptanzkriterien; Fehlervertrag um `message_index` und `categories` erweitern (vgl. GAP-B07).

### 5.2 API-Vertrag

#### GAP-B06 — Kompatibilitätsprofil fehlt (hoch)
- **Spec-Stellen:** §06: «begrenzte OpenAI-kompatible Text-Schnittstelle»; «kein clientseitiger system/developer-Role»; «unbekannte Parameter ablehnen»; «max_tokens ≤ 2048».
- **Auswirkung:** Übliche Integrationen scheitern am ersten Aufruf (Systemnachricht, Standardparameter, Responses API als SDK-Standard, Q1). Wert der Persona «Entwickler: kompatible API» gefährdet.
- **Lösungsoptionen:** (a) Parametermatrix mit drei Klassen: akzeptiert und weitergereicht / akzeptiert und verworfen (mit Hinweis-Header) / abgelehnt. (b) Client-`system` zulassen und wie Nutzertext prüfen, nach der serverseitigen Vorlage einordnen. (c) Strikt wie Spec, dafür Integrationsleitfaden und Beispielcode.
- **Empfehlung:** (a) in jedem Fall; (b) per ADR mit dem Security-Track prüfen. Derselbe Text ist als Nutzernachricht zulässig, der Schutz der Sperre ist also begrenzt; sie verhindert aber, dass Client-Text im Rang der serverseitigen Systemvorlage steht (siehe S2). Variante zu (b): Client-`system` annehmen, wie Nutzertext prüfen und als gekennzeichneten Nutzertext einreihen, nicht als Systemrolle an den Provider geben. `user`, `metadata`, `store` nie an den Provider weiterreichen. Standardwert für fehlendes `max_tokens` und die Umsetzung auf `max_completion_tokens` (Q3) im Adapter festlegen.
- **Entscheider:** Team (ADR-Kandidat «API-Kompatibilitätsprofil»), Auftraggeber für (b).
- **Backlog-Folge:** API-01 um Matrix und Vertragstests mit einem echten SDK-Client gegen den Fake Provider erweitern.

#### GAP-B07 — Fehlervertrag unvollständig; SDK wiederholt automatisch (hoch)
- **Spec-Stellen:** §06 Fehlervertrag: Codes 400–504; «Keine automatischen Retries nach unklarem Providerzustand».
- **Auswirkung:** Das Gateway wiederholt nicht, das Standard-SDK des Clients schon (Q1): Doppelabrechnung und Lastverstärkung bei überlastetem Klassifizierer. Fehlende Codes verhindern sinnvolle Client-Reaktionen; 403 ist doppeldeutig.
- **Lösungsoptionen:** (a) Vollständiger Fehlerkatalog mit Spalten «Providerkontakt ja/nein/unbekannt», «wiederholbar», «verrechnet»; neue Codes mindestens für Output-Sperre, Budget, Überlast, Sprache, Verlaufskonflikt, Auditfehler. (b) Antwortheader `x-should-retry: false` bei allen Fehlern nach Versand — das offizielle Python-SDK wertet ihn mit Vorrang vor dem Statuscode aus (Q2) — und `Retry-After` bei Überlast; ein `Retry-After` über 120 s unterbindet die Wiederholung im SDK ebenfalls (Q2). Beides ist Verhalten eines bestimmten Clients in der geprüften Version, kein Vertrag: Andere SDKs und eigene HTTP-Clients sind gesondert zu prüfen. (c) Strukturierte, rohwertfreie Details (`categories`, `message_index`, `phase`).
- **Empfehlung:** (a), (b), (c). Eigener Status für Policy-Sperren (z. B. 422) statt 403 prüfen.
- **Entscheider:** Team.
- **Backlog-Folge:** OpenAPI-Entwurf; T10 um «Client-SDK wiederholt nicht nach Versand» erweitern.

#### GAP-B08 — Low-Risk-Anwendungsfall, UNKNOWN und Systemvorlage nicht operationalisiert (kritisch)
- **Spec-Stellen:** §03 Datenklassen: UNKNOWN «nur für freigegebene Low-Risk-Anwendungsfälle nach Policy; sonst BLOCK»; Policy-Format: `unknown_content: block_unless_approved_low_risk_use_case`; §06: «optionale serverseitig ausgewählte Systemvorlage»; §10: «Pilot nur freigegebene Low-Risk-Workflows».
- **Auswirkung:** Fast jeder Text besteht überwiegend aus nicht klassifiziertem Inhalt. Ohne technische Definition, was ein freigegebener Anwendungsfall ist und wie ein Request ihm zugeordnet wird, sperrt das System entweder alles oder lässt alles Nichterkannte durch. Datenmodell (§05) und API (§06) enthalten dazu kein Feld.
- **Lösungsoptionen:** (a) Anwendungsfallprofil als Eigenschaft des Modell-Alias: Alias = Route + Systemvorlage + Profil; der Client wählt über `model`, die Freigabe erfolgt je Team/Servicekonto. (b) Eigenes Request-Feld mit serverseitiger Berechtigungsprüfung. (c) Profil nur an Servicekonto/Team gebunden.
- **Empfehlung:** (a): kein neues Clientfeld, bleibt SDK-kompatibel, löst zugleich die Auswahl der Systemvorlage. UNKNOWN als Restklasse definieren: aller Text ohne positiven Treffer, einschliesslich des Resttexts nach einer Transformation — nicht als Span-Klasse, die der Detektor liefert. Daraus folgt, dass jeder externe Request ein freigegebenes Profil braucht, nicht nur Requests ganz ohne Treffer. Für Systemvorlagen fehlen zudem Datenmodell, Versionierung und die Aussage, ob ihr Text selbst geprüft wird und zum Entscheidkontext zählt (vgl. GAP-B12).
- **Entscheider:** Auftraggeber (welche Profile im Pilot), Team (Modellierung).
- **Backlog-Folge:** Datenmodell (`model_routes` oder neue Tabelle), POL-01, API-01; Discovery fragt die konkreten Pilot-Anwendungsfälle ab.

#### GAP-B09 — Gesamt-Deadline, Timeouts, Client-Abbruch (mittel)
- **Spec-Stellen:** §08: «Hard limits und Timeouts»; §04 DoS/Kosten: «Zeit- und Concurrencylimits»; §02 Schritt 7: «Vollständige Antwort lokal puffern».
- **Auswirkung:** Ohne Streaming addieren sich Eingangsprüfung, Providerzeit und Ausgangsprüfung; die Summe kann übliche Proxy-Timeouts überschreiten (Annahme: 60 s). Bricht der Client ab, ist offen, ob der Providerabruf weiterläuft und wie das Audit endet.
- **Lösungsoptionen:** (a) Deadline-Budget je Phase und Gesamt-Deadline, dokumentiert und im Header ausgewiesen. (b) Client-Abbruch: Verarbeitung bis zum Auditabschluss fortsetzen, Antwort verwerfen. (c) Später asynchrones Job-Muster.
- **Empfehlung:** (a) und (b) im MVP.
- **Entscheider:** Team.
- **Backlog-Folge:** API-01, ROUTE-01; Lasttest T11.

### 5.3 Policy und Nachvollziehbarkeit

#### GAP-B10 — Wirkung von Änderungen auf laufende Requests; Kill-Switch (hoch)
- **Spec-Stellen:** §02 Schritt 3: «konsistenten, versionierten Momentaufnahme»; Schritt 6: «Modellroute aktiv prüfen»; §04: «sofortiger Widerruf», «betroffene Route abschalten»; T09.
- **Auswirkung:** Im Vorfall senden laufende Requests bis zum Timeout weiter; «sofort» ist nicht messbar definiert.
- **Lösungsoptionen:** (a) Momentaufnahme für die fachliche Policy, zusätzlich Live-Prüfung eines Sperrstatus (Mandant, Route, Schlüssel) unmittelbar vor dem Verbindungsaufbau und vor der Antwortfreigabe. (b) Zusätzlich Abbruch laufender Providerverbindungen. (c) Nur Momentaufnahme.
- **Empfehlung:** (a); maximale Propagationszeit als Anforderung festlegen und testen.
- **Entscheider:** Team.
- **Backlog-Folge:** POL-01, ROUTE-01; T09 um «Sperre während laufendem Request» erweitern.

#### GAP-B11 — «Lockerung» nicht berechenbar; Rollback-Blockade; Scope-Vorrang (hoch)
- **Spec-Stellen:** §03: «Vier-Augen-Prinzip für produktive Lockerungen»; §07: «Rollback als neue Aktivierung»; §05 `policy_activations.scope_id`.
- **Auswirkung:** Ein fehlerhafter Vergleich umgeht das Vier-Augen-Prinzip. Ein Notfall-Rollback kann an der zweiten Person scheitern. Ohne Vorrangregel ist die «effektive Policy» nicht eindeutig.
- **Lösungsoptionen:** (a) Formale Halbordnung auf Policies; nicht eindeutig strengere Änderungen gelten als Lockerung. (b) Reaktivierung einer früher freigegebenen Version innerhalb einer Frist ohne zweite Freigabe, aber mit Audit und Benachrichtigung. (c) Immer vier Augen. (d) Scope-Regel: die strengste zutreffende Policy gewinnt. (e) Notfallweg ohne Lockerung: Route oder Mandant sperren und auf die Plattform-Mindestregeln zurückfallen ist immer mit einer Person möglich, weil es keine Lockerung ist.
- **Empfehlung:** (a), (d), (e); Mindestbesetzung der Freigeberrolle im Onboarding prüfen. (b) nur als Änderungsvorschlag mit Zustimmung von Security und Auftraggeber: Es weicht vom Vier-Augen-Prinzip (§03) und von «Approval … kein User-Override» (§04 Policy Tampering) ab. Mit einem einzelnen übernommenen Policy-Admin-Konto liesse sich sonst eine ältere, lockerere Version reaktivieren. Falls (b), dann eng begrenzt: nur die unmittelbar vorherige Version, kurze Frist, Benachrichtigung des zweiten Freigebers. Der Blockadefall selbst ist ein Verfügbarkeits-, kein Sicherheitsproblem: Die fehlerhafte neue Policy ist strenger, nicht lockerer.
- **Entscheider:** Team; Security und Auftraggeber für (b).
- **Backlog-Folge:** POL-01 (Vergleichsalgorithmus mit eigenen Tests); T09.

#### GAP-B12 — Entscheidkontext unvollständig; Klassifizierer nicht deterministisch (hoch)
- **Spec-Stellen:** Leitplanken: «reproduzierbare Policy-Versionen»; §03 Detector-Port: «Modell- und Runtime-Version, Digest, Schema- und Prompt-Version pinnen»; §04 Audit-Allowlist: `policy_version`.
- **Auswirkung:** Ein Entscheid hängt von Policy, Plattform-Minimum, Regelsatz, Modell-Digest und Prompt-Version ab; protokolliert wird nur die Policy-Version. Zudem liefert ein LLM bei gleicher Eingabe nicht garantiert dasselbe Ergebnis (Annahme, zu messen). «Nachvollziehbar» ist damit nur eingeschränkt einlösbar.
- **Lösungsoptionen:** (a) Versions-Tupel als eine «Decision-Context-ID» je Ereignis. (b) Dokumentieren: reproduzierbar ist die Konfiguration, nicht der Einzelentscheid. (c) Feste Inferenzparameter und Messung der Streuung im Benchmark.
- **Empfehlung:** (a), (b), (c).
- **Entscheider:** Team.
- **Backlog-Folge:** AUD-01 (Feld), PRIV-01 (Messgrösse im Benchmark).

#### GAP-B13 — Schwellen ohne Konfidenzquelle (hoch)
- **Spec-Stellen:** §03 Policy-Format: `threshold: 0.35` usw., `uncertain: block`; §03 Detector-Port: «Selbst gemeldete Modellkonfidenz ist keine verlässliche Freigabebedingung»; Beispielresultat ohne Konfidenzfeld; §03 Detektion: «heuristischer Treffer mit eigener Konfidenz», «Konfidenz pro Kategorie kalibrieren».
- **Auswirkung:** Für LLM-Treffer nennt die Spec keinen Wert, der mit der Schwelle verglichen wird: Das Beispielresultat hat kein Konfidenzfeld, die Selbstauskunft des Modells ist als Freigabebedingung ausgeschlossen, und «pro Kategorie kalibrieren» sagt nicht, woraus. Ebenso offen ist die Richtung: Wird ein Treffer unter der Schwelle verworfen (dann wirkt niedrige Konfidenz als Freigabe, was der Wortlaut gerade ausschliesst) oder gilt er als «uncertain» und sperrt (dann führt jeder schwache Fehltreffer zur Sperre)? Die Policy-Semantik ist damit für die wichtigste Detektorquelle nicht eindeutig implementierbar.
- **Lösungsoptionen:** (a) LLM-Treffer zählen immer; Schwellen gelten nur für heuristische Regeltreffer. (b) Kalibrierte Konstanten je Kategorie und Detektorquelle aus dem Benchmark (entspricht am ehesten dem Wortlaut «pro Kategorie kalibrieren»). (c) Konfidenz aus Token-Wahrscheinlichkeiten; die Ollama-API bietet dafür `logprobs` an (Q9), die Eignung für strukturierte Ausgaben ist nicht geprüft.
- **Empfehlung:** (a) für den MVP, (b) als Ausbau; Policy-Format entsprechend umbenennen, damit kein Admin eine Wahrscheinlichkeit erwartet.
- **Entscheider:** Team.
- **Backlog-Folge:** POL-01, PRIV-01; Rule Builder in UI-01.

### 5.4 Kapazität und Verfügbarkeit

#### GAP-B14 — Langtexte: 64 KiB, Kontextfenster, Chunking (kritisch)
- **Spec-Stellen:** §06: «Payload ≤ 64 KiB»; §08: «≤ 5 s … bei 2 KiB Text»; §03: «bei Überlänge oder Trunkierung blockieren statt stillschweigend abschneiden».
- **Auswirkung:** Zwischen Latenzziel und zulässiger Grösse liegt Faktor 32. Je nach Laufzeitkonfiguration werden schon mittellange Texte systematisch gesperrt (Q4, Q5; Rechnung in S4), oder die Prüfung dauert ein Vielfaches des Ziels. Entitätenreiche Texte sprengen das Ausgabelimit des Klassifizierers.
- **Lösungsoptionen:** (a) MVP-Grenze auf die Grösse senken, die der Benchmark im Latenzziel bestätigt, mit klarer 413-Meldung. (b) Chunking mit Überlappung, deterministischer Zusammenführung und Sperre bei Widerspruch zwischen Fenstern. (c) Zweistufige Prüfung: Regeln auf dem ganzen Text, LLM fensterweise parallel. (d) Latenzziele je Grössenklasse.
- **Empfehlung:** (d) sofort; (a) für den Pilot; (b)/(c) im Spike als Messreihe (2/8/16/32/64 KiB, 0/10/100 Entitäten).
- **Entscheider:** Team (ADR-Kandidat «Langtext-Strategie»), Auftraggeber für die Pilotgrenze.
- **Backlog-Folge:** PRIV-01-Benchmark um Grössenklassen erweitern; T18.

#### GAP-B15 — Aufrufe je Request, Queue, Fairness, Kaltstart, Egress-Recheck (hoch)
- **Spec-Stellen:** §02 Schritt 5: «unabhängig erneut prüfen»; §03 Verarbeitungsstrategie Punkt 5: «ein erneuter Egress-Check untersucht verbleibende Treffer, Platzhalter und sensible Kontexte»; §08: «Parallelität deckeln, bounded queue und Timeouts»; §03: «keine Chat-Historie zwischen Requests».
- **Auswirkung:** Die Inferenzlast je Nutzeranfrage ist ein Mehrfaches dessen, was das Latenzziel unterstellt, und wächst im Chat mit jeder Runde. Ohne Fairness blockiert ein Batch-Client alle Mandanten. Kaltstarts erzeugen Sperren (Q5). Nicht geregelt ist ausserdem, was bei einem Treffer im Recheck geschieht: sperren oder erneut transformieren, und mit welcher Obergrenze für Durchläufe.
- **Lösungsoptionen:** (a) Egress-Recheck als deterministische Prüfung definieren (Regeln plus exakte Suche nach allen erkannten Werten), ohne zweiten LLM-Lauf. (b) Faire Warteschlange mit Obergrenze je Mandant und Vorrang für interaktive Requests. (c) Modell dauerhaft geladen halten; Readiness erst nach Warmlauf. (d) Überlast als 503 mit `Retry-After`. (e) Je-Nachricht-Klassifizierung als Voraussetzung für spätere Entlastung (GAP-B01 b/c).
- **Empfehlung:** (a) bis (d). (a) ist ein Änderungsvorschlag und braucht die Zustimmung des Security-Tracks: «unabhängig» kann als zweiter Modelllauf gelesen werden, und «sensible Kontexte» lassen sich mit Regeln und exakter Suche nicht prüfen. Wird (a) gewählt, entfällt dieser Teil der zweiten Prüfung; das ist als Restrisiko auszuweisen.
- **Entscheider:** Team.
- **Backlog-Folge:** PRIV-01/PRIV-02, OPS-01; Kapazitätsmodell (Requests/min je GPU) als Spike-Ergebnis.

#### GAP-B16 — 99.5 % unter fail-closed nicht definiert; Einzelausfallpunkte (kritisch)
- **Spec-Stellen:** §08: «99.5 % Gateway-Verfügbarkeit monatlich (Provider separat)», «keine Fail-open-Option»; §03 Fail closed.
- **Auswirkung:** 99.5 % pro Monat erlauben 3.6 Stunden Ausfall (0.005 × 720 h bei 30 Tagen). Klassifizierer und Audit-Datenbank sind je für sich betriebsnotwendig (§03 Fail closed, §04 «bei Auditstart nicht verfügbar keine externe Anfrage»); fällt einer aus, sperrt das Gateway korrekt, ist aber unbenutzbar. Für Zählerdienst, Identity Provider und Secret Store ist das Verhalten bei Ausfall nicht festgelegt; unter «keine Fail-open-Option» wären auch sie betriebsnotwendig (vgl. GAP-B27, B32). Rechenbeispiel (Annahme, keine Messung): Vier in Reihe notwendige Komponenten mit je 99.9 % ergeben zusammen rund 99.6 % (0.999⁴), mit je 99.8 % rund 99.2 % (0.998⁴). Ein einzelner GPU-Knoten macht das Ziel von Wartung, Treiber-Update oder Speicherfehler abhängig. Ohne Definition ist das Ziel weder vertraglich zusagbar noch dimensionierbar.
- **Lösungsoptionen:** (a) SLI definieren: Anteil der Requests, die innerhalb der Deadline einen **fachlichen** Entscheid erhalten; technische Sperren zählen als Fehler. (b) Pilot mit Servicezeiten (Bürozeiten) und angekündigten Wartungsfenstern statt 24/7-Ziel. (c) Zweiter Inferenzknoten (Kostenwirkung siehe internes Dokument, nicht im Repo). (d) Ziel beibehalten, fail-closed-Sperren nicht zählen (nicht empfohlen: verdeckt reale Ausfälle).
- **Empfehlung:** (a) und (b) für den Pilot; (c) als Bedingung für ein späteres 24/7-Versprechen.
- **Entscheider:** Auftraggeber (Zusage), Team (SLI).
- **Backlog-Folge:** OPS-01 (SLI-Messung, Alarmierung); Vertragsanhang in LEG-01.

#### GAP-B17 — Klassifizierer und Generationsmodell auf einer GPU; lokale Route (mittel)
- **Spec-Stellen:** §08: «Trennung von Privacy-Klassifikation und generativem LLM; beide unabhängig konfigurieren»; §03: «Lokale Route ist keine pauschale Ausnahme: eigene freigegebene Policy».
- **Auswirkung:** On-Prem teilen sich beide Modelle typischerweise eine GPU; passt nicht beides in den VRAM, entlädt die Laufzeit Modelle und reiht Requests ein (Q5). Ob eine rein lokale Route den LLM-Klassifizierer überhaupt braucht, ist nicht entschieden.
- **Lösungsoptionen:** (a) Getrennte Inferenzinstanzen mit festen Speicherbudgets. (b) Policy-Profil «lokal» mit Regelprüfung ohne LLM-Klassifizierung als bewusster, dokumentierter Entscheid. (c) Zwei GPUs als Mindestausstattung.
- **Empfehlung:** (a) technisch; (b) dem Auftraggeber und Privacy vorlegen.
- **Entscheider:** Team; Auftraggeber/Recht für (b).
- **Backlog-Folge:** ADR-003/ADR-008; Referenzhardware-Messung.

### 5.5 Provider und Output

#### GAP-B18 — «Eindeutig nicht gesendet», Timeouts, 429, Circuit Breaker, manuelles Failover (hoch)
- **Spec-Stellen:** §06: «vor Versand begrenzte Wiederholung nur für eindeutig nicht gesendete Requests»; §04: «circuit breaker»; §02 Schritt 6: «kein automatischer Regionswechsel»; T10.
- **Auswirkung:** Ohne exakte Abgrenzung wiederholt der Adapter zu viel (Doppelversand) oder nie. Fehlende Timeoutwerte machen Kapazität und Deadline unplanbar. Providerausfall = Produktausfall ohne beschriebenen Handlungsweg.
- **Lösungsoptionen:** (a) Definition: wiederholbar ist nur ein Fehler vor dem ersten gesendeten Byte auf einer frisch aufgebauten Verbindung. (b) Providerseitiges Streaming mit vollständiger Pufferung im Gateway, um Hänger an Token-Abständen zu erkennen. (c) Provider-429 als eigener Code ohne automatische Wiederholung. (d) Circuit Breaker je Route und Mandant, Halboffen-Probe mit echtem Nutzerrequest statt synthetischem Aufruf. (e) Vorab freigegebene Zweitroute als eigener Alias, den der Client ausdrücklich wählt.
- **Empfehlung:** (a), (c), (d), (e); (b) per ADR, weil der Wortlaut «kein Streaming» berührt ist.
- **Entscheider:** Team.
- **Backlog-Folge:** ROUTE-01; T10 um die Abgrenzungsfälle erweitern; Runbook «Provider deaktivieren».

#### GAP-B19 — Doppelabrechnung nur dokumentiert (mittel)
- **Spec-Stellen:** §06: «Keine persistente Response-Idempotency-Cache im MVP; dokumentiere mögliche Doppelabrechnung bei Client-Retry».
- **Auswirkung:** Kostenrisiko liegt beim Kunden; mit Standard-SDK-Verhalten tritt es ohne Fehlbedienung ein (GAP-B07).
- **Lösungsoptionen:** (a) Nur dokumentieren. (b) Vom Client erzeugter `Idempotency-Key`; das Gateway führt nur den Status «läuft/abgeschlossen» mit kurzer Laufzeit im Zählerdienst (keine Antwort, kein Inhaltsbezug) und weist Duplikate mit 409 und `x-should-retry: false` ab, weil das SDK 409 sonst wiederholt (Q1). (c) Antwort-Cache (widerspricht den Leitplanken).
- **Empfehlung:** (b) zusammen mit `x-should-retry: false`; der Schlüssel darf nicht aus dem Inhalt abgeleitet sein. Grenze von (b): Das offizielle Python-SDK sendet von sich aus keinen Idempotency-Schlüssel (Q2); der Schutz greift nur, wenn der Entwickler den Header selbst setzt. Das SDK sendet bei Wiederholungen den Header `x-stainless-retry-count` (Q2); er ist clientseitig gesetzt und taugt nur als Hinweis, nicht als Kontrolle.
- **Entscheider:** Team, Auftraggeber.
- **Backlog-Folge:** COST-01/API-01; Kundendokumentation.

#### GAP-B20 — Providerfehler ohne Ursache; Provider-Request-ID fehlt (mittel)
- **Spec-Stellen:** §02 Schritt 7: «keine rohen Providerfehler weiterreichen»; §04 Audit-Allowlist.
- **Auswirkung:** Betrieb kann Providerfehler nicht einordnen; Abrechnungsabgleich und Löschersuchen beim Provider sind nicht adressierbar.
- **Lösungsoptionen:** (a) Geschlossene Fehlerklassen (Enum) aus Status und strukturierten Fehlerfeldern des Providers, nie Freitext. (b) Provider-Antwort-ID als Metadatum im Audit. (c) Eigene Korrelations-ID an den Provider senden, sofern unterstützt.
- **Empfehlung:** (a) und (b); Privacy prüft, ob die Provider-ID als personenbezogenes Metadatum gilt.
- **Entscheider:** Team, Recht/Privacy.
- **Backlog-Folge:** ROUTE-01, AUD-01 (Allowlist-Erweiterung).

#### GAP-B21 — Output-Policy undefiniert (hoch)
- **Spec-Stellen:** §03 Output: «neue sensible Daten blockieren oder redigieren»; Policy-Format: `output_mode: enforce`; §03 Fail closed: «Antwort sperren und Ereignis dokumentieren»; §04 PII-Leak: «Outputprüfung»; T04: «Output enthält neue sensible Daten» → «Block/Redaction; kein roher Output».
- **Auswirkung:** Legitime Antworten (öffentlich bekannte Namen, Musteradressen, Code) werden verändert oder verworfen, nachdem sie bezahlt sind. Das Verhalten ist für Nutzer nicht vorhersehbar. Ungeregelt sind auch abgewandelte Platzhalter und abgeschnittene Antworten (S6).
- **Lösungsoptionen:** (a) Eigene Aktionstabelle für den Ausgang: SECRET und strukturierte Kennzeichen durchsetzen; PERSON/CONTACT nur markieren (Hinweis, keine Veränderung); HIGH_RISK nach Profil. (b) Gleiche Tabelle wie am Eingang. (c) Werte, die am Eingang erlaubt durchgingen, am Ausgang zulassen. (d) Unbekannte Platzhalter maskieren statt sperren.
- **Empfehlung:** (a), (c), (d) als Änderungsvorschlag; der Entscheid verschiebt Restrisiko und gehört zum Auftraggeber und zu Privacy. «Nur markieren» für PERSON/CONTACT weicht von T04 und §04 ab und gilt bis zu diesem Entscheid nicht. Zwei Punkte gehören in die Abwägung: Bei API-Integrationen kann die Antwort an Dritte weitergehen, die Begründung «gleicher Nutzer» trägt dort nicht (Vorschlag: je Profil, im Zweifel durchsetzen). Und was am Ausgang nur markiert wird, trifft in der nächsten Chat-Runde als Verlauf auf die Eingangs-Policy (S1); beide Tabellen müssen zusammen entworfen und mit Mehrrunden-Fixtures getestet werden.
- **Entscheider:** Auftraggeber/Recht (Risikoabwägung), Team (ADR-Kandidat «Output-Policy»).
- **Backlog-Folge:** PRIV-03; T04 um Negativfälle «legitimer Inhalt bleibt erhalten» ergänzen.

#### GAP-B22 — Kein Abnahmekriterium für Fehlblockaden (hoch)
- **Spec-Stellen:** §10 Erkennungsbenchmark: Recall-/Precision-Ziele; §01 Metriken: «Block-/Redaction-Rate, falsch positive Entscheidungen»; §03: `uncertain: block`.
- **Auswirkung:** Die Abnahme prüft, was nicht hinausgehen darf, aber nicht, wie viel Legitimes hinausgehen kann. Hohe Blockquoten treiben Nutzer zu direkten Drittanbieterdiensten, die das Gateway nicht kontrolliert (§04 Grenzen) — das Produkt verfehlt dann seinen Zweck trotz bestandener Tests.
- **Lösungsoptionen:** (a) Zweites Holdout aus unkritischen Alltagstexten je Sprache mit Zielwert für die Durchlassquote. (b) Blockquote je Pilot-Anwendungsfall als Pilot-Abbruchkriterium. (c) Nur beobachten.
- **Empfehlung:** (a) und (b); Zielwert nach dem Spike festlegen, nicht vorher raten.
- **Entscheider:** Auftraggeber.
- **Backlog-Folge:** QA-01 (zweiter Datensatz), PILOT-01 (Kriterien).

### 5.6 Sprache und Qualitätssicherung

#### GAP-B23 — Sprach-Gate (hoch)
- **Spec-Stellen:** §03 Detektion: «Unbekannte Sprache im externen MVP blockieren»; Policy-Format: `supported_languages`, `unknown_language: block`; §01: «übersetzen».
- **Auswirkung:** Kurze Folgenachrichten, Code, Tabellen und Mundart werden je nach Auslegung gesperrt; Übersetzungen in oder aus anderen Sprachen sind nicht möglich, ohne dass dies kommuniziert ist.
- **Lösungsoptionen:** (a) Gate je Nachricht, erst ab Mindestlänge; darunter Regeln und Klassifizierer ohne Sprachurteil; Sperre nur, wenn eine nicht unterstützte Sprache sicher erkannt ist. (b) Inhaltstyp «Code/strukturiert» als eigene, im Benchmark geprüfte Klasse. (c) Strikte Auslegung. (d) Übersetzungsgrenzen in UI und Dokumentation ausweisen. (e) Sprachurteil über den ganzen Request statt je Nachricht: Kurze Nachrichten übernehmen die Sprache des übrigen Verlaufs; gesperrt wird, wenn auch der ganze Request unbestimmbar bleibt.
- **Empfehlung:** (b), (d), (e); (a) nur als Änderungsvorschlag. Komponente für die Spracherkennung und ihre Lizenz im Stack festlegen. (a) kehrt die Beweislast um und weicht damit eine Fail-closed-Regel auf («Sprache unbekannt … kein ungeprüfter Egress», §03): Ein Text in einer nicht unterstützten Sprache, der nicht «sicher erkannt» wird, ginge mit einer Erkennung hinaus, die für diese Sprache nie gemessen wurde. Das ist kein Team-Entscheid allein. (e) hält den Wortlaut ein und löst den häufigsten Fall (kurze Folgenachricht), nicht aber die erste Nachricht eines Gesprächs.
- **Entscheider:** Team (ADR-Kandidat «Sprach-Gate»); Security und Auftraggeber für (a); Auftraggeber für Mundart und Italienisch im Pilot.
- **Backlog-Folge:** PRIV-01; Fixtures T02/T18.

#### GAP-B24 — Benchmark ohne reale Textformen; LLM-Tests in CI (mittel)
- **Spec-Stellen:** §10: «Mindestens 300 annotierte synthetische Texte je DE/EN/FR»; Release Gates: «T16–T20 bestanden»; §08: «CI ephemeral».
- **Auswirkung:** Der Datensatz bildet Kurztexte, Chatverläufe, Code, Tabellen und Mundart nicht ab. T16–T20 brauchen ein echtes Modell; übliche CI-Runner haben keine GPU (Annahme), und nicht deterministische Ergebnisse machen Gates instabil.
- **Lösungsoptionen:** (a) Strata im Datensatz und Auswertung je Stratum. (b) Zwei Testebenen: deterministischer Stub-Klassifizierer in jeder Pipeline, echte Modellläufe geplant auf dedizierter Hardware mit statistischen Schwellen. (c) Alles auf GPU-Runnern.
- **Empfehlung:** (a) und (b).
- **Entscheider:** Team.
- **Backlog-Folge:** QA-01 vorziehen und teilen; SEC-01/OPS-01 (Runner).

### 5.7 Datenlebenszyklus und Betrieb

#### GAP-B25 — Löschung gegen append-only Audit, Export, Backups (hoch)
- **Spec-Stellen:** §05: «Getrennte Audit-Schreibrolle ohne UPDATE/DELETE; Retention über eng begrenzte Maintenance-Rolle»; §04: «Export in getrennten kontrollierten Speicher, Integritätscheck»; §05 Retention: «restore mit erneuter Anwendung von Löschaufträgen».
- **Auswirkung:** Offboarding und reguläre Retention können die Integritätsprüfung brechen oder Daten im Exportspeicher zurücklassen. Löschaufträge gehen bei einem Restore verloren.
- **Lösungsoptionen:** (a) Integritätskette je Mandant und Zeitabschnitt mit signierten Abschlussmarken; gelöscht werden ganze Abschnitte. (b) Lösch-Ledger ausserhalb der wiederherstellbaren Datenbank, nach jedem Restore zwingend angewendet. (c) Minimaler Löschnachweis ohne Personenbezug. (d) Legal-Hold-Merkmal, das Retention und Löschung anhält. (e) Verzeichnis aller Datenorte je Mandant.
- **Empfehlung:** (a) bis (e); gehört in ADR-006.
- **Entscheider:** Team, Recht (Fristen, Nachweisumfang).
- **Backlog-Folge:** AUD-01, DB-01, OPS-01; T12 um «Restore nach Löschung» erweitern.

#### GAP-B26 — `actor_ref`: Auflösung, Auskunft, Überwachungsrisiko (mittel)
- **Spec-Stellen:** §04: «pseudonymer actor_id»; §09: «Unterstützung für Auskunft/Löschung über vorhandene Metadaten»; §01: «keine verdeckte Mitarbeitendenüberwachung»; §07: «keine individuellen Produktivitätsprofile».
- **Auswirkung:** Auskunft verlangt Auflösbarkeit; ein Audit-Export je Akteur erlaubt genau die Auswertung je Person, die das Produkt ausschliesst. Kategorienzählungen je Akteur können Rückschlüsse auf sensible Inhalte zulassen.
- **Lösungsoptionen:** (a) Mandantenspezifisch verschlüsselte Akteur-Referenz; Auflösung nur über einen protokollierten, begründungspflichtigen Vorgang. (b) Export standardmässig ohne Akteur-Referenz. (c) Löschung des Mandantenschlüssels beim Offboarding.
- **Empfehlung:** (a), (b), (c); rechtlich prüfen.
- **Entscheider:** Recht/Privacy, Auftraggeber.
- **Backlog-Folge:** AUD-01, IAM-01; DSFA-Vorlage in LEG-01.

#### GAP-B27 — RPO 24 h gegen Audit und Budget; Zähler nur flüchtig (hoch)
- **Spec-Stellen:** §08: «RPO ≤ 24 h, RTO ≤ 4 h für persistente Metadaten»; §04 Audit Tampering; §02 Stack: «Redis-kompatibler Dienst nur für Zähler».
- **Auswirkung:** Ein Restore kann bis zu einem Tag Auditereignisse über real erfolgte Versände löschen; der Nachweiszweck des Audits ist damit nicht gedeckt. Gehen Zähler verloren, sind Budgets zurückgesetzt.
- **Lösungsoptionen:** (a) Kontinuierliche Log-Archivierung mit Wiederherstellung auf einen Zeitpunkt für die Audit-Datenbank; RPO im Minutenbereich. (b) Zeitnaher Export in den getrennten Speicher als zweite Quelle. (c) Budgetwahrheit in PostgreSQL, Zählerdienst nur als Beschleuniger; Verhalten bei dessen Ausfall festlegen.
- **Empfehlung:** (a) und (c); (b) nach ADR-006.
- **Entscheider:** Team; Auftraggeber (Kostenwirkung).
- **Backlog-Folge:** OPS-01, COST-01; T12.

#### GAP-B28 — On-Prem: MVP-Scope unklar; Paketierung, IdP, KMS, Hardware (hoch)
- **Spec-Stellen:** P09 (Must): «optional vollständig isoliertes Single-Tenant-Deployment»; §02 ADR-008; §10 T15; §11: R1.1 «On-prem-Hardening», kein On-Prem-Ticket.
- **Auswirkung:** Ist On-Prem Teil des Pilots, fehlen Tickets für Offline-Paket, Signaturprüfung, Modellimport, lokalen IdP, lokalen Secret Store, Referenzhardware und Upgrade-Test; das sprengt die Roadmap. Ist es nicht Teil, ist P09 als «Must» irreführend.
- **Lösungsoptionen:** (a) MVP = Managed SaaS; On-Prem als eigenes Release mit eigenem Gate; im MVP nur Architektur-Vorkehrungen (keine Cloud-Abhängigkeit im Kern, T15 als Smoke-Test in Compose). (b) On-Prem im MVP mit verlängerter Roadmap. (c) On-Prem zuerst, falls die Discovery das verlangt.
- **Empfehlung:** (a), vorbehältlich Discovery; P09 in zwei Anforderungen teilen.
- **Entscheider:** Auftraggeber, Team.
- **Backlog-Folge:** eigenes Epic; ADR-008 inhaltlich ausbauen.

#### GAP-B29 — Lizenz, Updates, Support ohne Heartbeat/Telemetrie (mittel)
- **Spec-Stellen:** §08: «offline-tauglich ohne Lizenz-Heartbeat/Telemetry»; Release Gate: «offline install/upgrade test und SBOM für Kunden».
- **Auswirkung:** Kein Mechanismus für Laufzeitende, Versionsüberblick und Schwachstellenmeldung; Support ohne Einblick.
- **Lösungsoptionen:** (a) Rein vertragliche Lizenz. (b) Signierte Offline-Lizenzdatei mit Ablauf, bei Ablauf nur Warnung im Admin-UI. (c) Wie (b), aber Sperre. (d) Vom Kunden prüfbares Support-Bundle nur mit Metadaten; Sicherheitsmeldungen über einen festen Kanal.
- **Empfehlung:** (b) und (d); (c) kollidiert mit der Verfügbarkeit beim Kunden.
- **Entscheider:** Auftraggeber.
- **Backlog-Folge:** On-Prem-Epic; Runbook «Upgrade».

#### GAP-B30 — Umfangsermittlung ohne Rohtexte; Wirksamkeitsproben (hoch)
- **Spec-Stellen:** §04 Incident Response: «Umfang und Empfänger ermitteln … Keine Rohtexte für Forensik nachträglich sammeln»; §09 TOM: «regelmässige Wirksamkeitstests».
- **Auswirkung:** Bei einer Erkennungslücke ist der Umfang nur als Obergrenze bestimmbar; Kundeninformation muss vom ungünstigsten Fall ausgehen. Ein Qualitätsrückgang wird im Betrieb nicht bemerkt.
- **Lösungsoptionen:** (a) Synthetische Proben mit bekannten Testwerten periodisch und nach jeder Änderung durch die produktive Kette gegen eine Null-Route; Alarm bei Abweichung. (b) Incident-Runbook mit Worst-Case-Regel und Textbausteinen. (c) Beweissicherungs-Merkmal, das Retention anhält (vgl. GAP-B25 d). (d) Rohtexterfassung im Vorfall (verletzt die Leitplanke; nicht empfohlen).
- **Empfehlung:** (a), (b), (c).
- **Entscheider:** Team, Recht/Privacy.
- **Backlog-Folge:** OPS-01 (Proben, Runbook «Datenschutzvorfall»); Release Gate.

#### GAP-B31 — Diagnose-Metadaten nicht auf Allowlist; Supportprozess (hoch)
- **Spec-Stellen:** §04 Audit und Fehler: Allowlist; Leitplanken: «keine Rohtexte in … Supporttools»; §04 Rollen: «Supportzugriff … keine Rohtexte».
- **Auswirkung:** Weder Betrieb noch Kunde können erklären, warum etwas gesperrt wurde. Fehlmeldungen aus dem Feld sind nicht reproduzierbar; die Erkennung kann nicht gezielt verbessert werden.
- **Lösungsoptionen:** (a) Allowlist um inhaltsfreie Diagnosefelder erweitern: Phase, Grundcode, Detektorquelle, Regel-ID, Nachrichtenindex, Grössenklasse, Komponentenversionen. (b) Erklärmodus der Vorschau für den Nutzer selbst (Kategorie und Position, keine Speicherung). (c) Anleitung, wie Kunden ein synthetisches Nachstellbeispiel erzeugen. (d) Zeitlich begrenzte Diagnoseaufzeichnung mit Kundeneinwilligung (nicht im MVP; Leitplankenkonflikt).
- **Empfehlung:** (a), (b), (c). Zu prüfen: ob Regel-ID oder Position bei mandantenspezifischen Regeln Rückschlüsse auf Inhalte erlauben.
- **Entscheider:** Team, Recht/Privacy.
- **Backlog-Folge:** AUD-01, UI-01; Support-Runbook.

#### GAP-B32 — Budgetsemantik, Schätzung, Preise, Reservation (hoch)
- **Spec-Stellen:** P08: «Rate-/Budgetlimits»; §06: «Usage nur wenn Provider liefert, sonst weglassen»; §05 `usage_daily`; T11: «Limits atomar».
- **Auswirkung:** Budgets sind nicht implementierbar, solange Einheit und Verhalten fehlen. Ohne Usage und bei unklarem Zustand lassen sich Limits unterlaufen oder werden zu früh erreicht. Kostenangaben im Dashboard sind Schätzungen, ohne dass dies ausgewiesen ist.
- **Lösungsoptionen:** (a) Budget in Tokens je Mandant und optional je Team/Servicekonto und Monat; Geldbetrag nur als gekennzeichnete Schätzung. (b) Reservation vor dem Versand (geschätzte Eingabe plus `max_tokens`), Abrechnung nach Antwort; bei unklarem Zustand bleibt die Reservation bestehen. (c) Preistabelle je Route mit Gültigkeit. (d) Eigener Fehlercode. (e) Getrennte Quote für lokale Prüfung und Vorschau.
- **Empfehlung:** (a) bis (e); Monatsabgleich mit der Providerrechnung als Betriebsprozess.
- **Entscheider:** Auftraggeber (Einheit, harte Sperre), Team.
- **Backlog-Folge:** COST-01 aufteilen; Datenmodell ergänzen.

#### GAP-B33 — Audit-Zustandsmodell, verwaiste Starts, Abschlussfehler, Drain (hoch)
- **Spec-Stellen:** §02 Schritt 8: «Auditabschluss schreiben, erst dann gefilterte Antwort zurückgeben»; §04: «bei Abschlussfehler nach Versand Antwort nicht freigeben, Alarm auslösen und vorab geschriebenes Start-Ereignis zur Rekonstruktion nutzen»; T14.
- **Auswirkung:** Ohne Ereignis unmittelbar vor dem Versand ist ein verwaister Start nicht interpretierbar. Deployments und Abstürze erzeugen dieselben Spuren wie Auditfehler; Alarme verlieren ihre Aussagekraft.
- **Lösungsoptionen:** (a) Ereignisfolge wie im Diagramm zu S12, mit zwingendem Ereignis vor dem Verbindungsaufbau. (b) Begrenzte Wiederholung des Abschlussschreibens innerhalb der Deadline, danach Verwerfen. (c) Abgleichjob, der überfällige Starts mit einem Folgeereignis abschliesst und alarmiert. (d) Drain-Zeit beim Herunterfahren mindestens so lang wie die Gesamt-Deadline. (e) Lokaler, dauerhafter Zwischenspeicher für Abschlussereignisse, der die Freigabe erlaubt.
- **Empfehlung:** (a) bis (d); (e) nur per ADR-006, weil es die Invariante aufweicht.
- **Entscheider:** Team.
- **Backlog-Folge:** AUD-01; T14 um Absturz- und Deployment-Fall erweitern; OPS-01.

#### GAP-B36 — Tagesgrenze, Währung, Kosten von Verbindungstests (niedrig)
- **Spec-Stellen:** §05 `usage_daily(day, …, currency)`; §07 Model Routes: «Verbindungstest mit synthetischem Text».
- **Auswirkung:** Tageswerte in UTC verschieben Monatsgrenzen gegenüber der Ortszeit; Verbindungstests verursachen Providerkosten und Audit-Einträge ohne Kennzeichnung.
- **Lösungsoptionen:** (a) Zeitzone und Währung je Mandant festlegen. (b) Verbindungstests als eigener Ereignistyp, gegen Budget gerechnet und begrenzt.
- **Empfehlung:** (a) und (b).
- **Entscheider:** Team.
- **Backlog-Folge:** COST-01, ROUTE-01.

GAP-B34 und GAP-B35 (Roadmap) sind in Abschnitt 7 ausgeführt.

## 6. Zielkonflikte

| Nr. | Konflikt | Warum nicht gleichzeitig erfüllbar | Vorschlag für den Produktumgang |
|---|---|---|---|
| ZK-1 | Nutzbarkeit ↔ keine Reidentifikation (P07, §07) | Ergebnis ist nur mit den Originalwerten verwendbar; das Gateway darf sie nicht zurückgeben. | Rückführung dorthin verlagern, wo die Originale ohnehin liegen: auf das Endgerät, als bewusste Nutzeraktion (GAP-B04). Serverseitig weiterhin kein Mapping. |
| ZK-2 | Fail-closed ↔ Verfügbarkeit 99.5 % (§03, §08) | Jede Abhängigkeit der Prüfkette wird betriebsnotwendig; mehr Sicherheit senkt die Verfügbarkeit. | Verfügbarkeit ehrlich als «fachlicher Entscheid innerhalb Deadline» messen, Pilot mit Servicezeiten, Redundanz erst für ein 24/7-Versprechen (GAP-B16). Kein Fail-open. |
| ZK-3 | Latenz ↔ vollständige Prüfung (§08, §02 Schritt 4–7) | Vollständige Ein- und Ausgangsprüfung plus Pufferung addieren sich; im Chat wächst der Aufwand je Runde. | Latenzziele je Grössenklasse, Grössenlimit des Pilots am Benchmark ausrichten, deterministischer Egress-Recheck, Fortschrittszustände im UI (GAP-B14, B15, B09). |
| ZK-4 | Keine Rohtexte ↔ Fehlersuche, Support, Forensik (Leitplanken, §04) | Fehler sind ohne Eingabe nicht reproduzierbar; Vorfallumfang nicht bestimmbar. | Inhaltsfreie Diagnosefelder, Erklärmodus für den Nutzer selbst, synthetische Proben im Betrieb, Worst-Case-Regel im Runbook (GAP-B30, B31, B20). Keine Ausnahme für Rohtexte. |
| ZK-5 | Blockquote ↔ Akzeptanz (§03 `uncertain: block`, §01) | Jede Senkung des Leckrisikos erhöht Fehlblockaden; frustrierte Nutzer weichen auf unkontrollierte Dienste aus. | Zweites Abnahmekriterium «Durchlassquote für unkritische Texte», Blockquote als Pilotkriterium, enge, klar benannte Anwendungsfallprofile statt allgemeiner Freigabe (GAP-B22, B08). |
| ZK-6 | Zustandslosigkeit ↔ Gesprächskonsistenz und Idempotenz (§03, §06) | Stabile Platzhalter und Duplikaterkennung brauchen Wissen über frühere Requests. | Zustand beim Client halten, vom Gateway versiegelt und ohne Klartext; serverseitig höchstens inhaltsfreier Kurzzeitstatus (GAP-B01, B19). |
| ZK-7 | OpenAI-Kompatibilität ↔ striktes Schema (§06) | Kompatible Clients senden Felder, die die Spec ablehnt. | Explizites Profil mit drei Parameterklassen; nicht «kompatibel», sondern «Profil X» kommunizieren (GAP-B06). |
| ZK-8 | Append-only Audit ↔ Löschpflichten (§04, §05) | Unveränderlichkeit und Löschbarkeit schliessen sich auf Zeilenebene aus. | Unveränderlich innerhalb der Aufbewahrung, löschbar in ganzen, signiert abgeschlossenen Abschnitten je Mandant (GAP-B25). |
| ZK-9 | Offline ohne Telemetrie ↔ Wartbarkeit (§08) | Ohne Rückkanal kein Versionsüberblick, keine Lizenzkontrolle, kein Ferndiagnose-Support. | Signierte Offline-Pakete und Lizenzdatei mit Warnung statt Sperre, kundengeprüftes Support-Bundle (GAP-B29). |
| ZK-10 | Nachvollziehbarkeit je Akteur ↔ keine Mitarbeitendenüberwachung (§04, §01) | Derselbe Datensatz dient Auskunft und ermöglicht Profile. | Akteur-Referenz verschlüsselt, Auflösung als protokollierter Einzelfall, Exporte standardmässig ohne Referenz (GAP-B26). |
| ZK-11 | Reproduzierbare Entscheide ↔ LLM-Klassifizierer (Leitplanken, §03) | Gleiches Modell kann bei gleicher Eingabe abweichen. | Versprechen präzisieren: reproduzierbar ist die Konfiguration; Streuung messen und ausweisen (GAP-B12). |

## 7. Unrealistische oder riskante Annahmen der Roadmap

Bezug: Master v0.2 §11 (Annahme «zwei erfahrene Full-Stack/Backend-Entwickler plus punktuelle Security-/Privacy-Fachperson und Product Owner», «12–16 Wochen … keine Zusage») und §12 «Erster Sprint».

**GAP-B34 — Reihenfolge und Umfang (hoch).**
1. **Grösstes Risiko zu spät.** Klassifizierer und Benchmark liegen in S2 (Woche 5–6), und PRIV-01 hängt über API-01 → DB-01 → IAM-01 → SEC-01 → ARCH-01 → DISC-01 an einer linearen Kette. §12 Punkt 3 verlangt dagegen «Starte mit einem lokalen Classifier-Spike». Von dessen Ergebnis hängen Hardware, Kosten, Latenzziel, Grössenlimit und mehrere Befunde dieses Dokuments ab. → Spike ohne Abhängigkeiten in S0.
2. **Benchmark-Datensatz ist nicht geplant.** PRIV-01 soll T16–T20 in Woche 6 erfüllen; der Datensatz (mindestens 900 annotierte Texte, 100 Treffer je kritischer Kategorie, Kalibrierung und Holdout getrennt, §10) erscheint nur indirekt in QA-01 am Schluss. Aufwand nach unserer Einschätzung mehrere Personenwochen inklusive französischer Fachkontrolle (Annahme).
3. **S0 ist überladen.** 10–15 Interviews in mindestens drei Branchen, Threat Model, ADR-001 bis 008, klickbare Demo, Lizenz- und Provider-Review in zwei Wochen; §12 «Erster Sprint» fügt Spike, Repo-Gerüst mit CI, RLS-Spike, OpenAPI-Entwurf und Bibliotheksliste hinzu (die Spec sagt nicht, ob damit S0 oder S1 gemeint ist; Repo, CI und RLS stehen in §11 unter S1). Allein die Terminfindung für Interviews dauert erfahrungsgemäss länger (Annahme).
4. **S2 enthält den Produktkern** (Classifier, Benchmark, CH-Regeln, Policy, Transformation) in zwei Wochen.
5. **S4 unterschätzt das UI.** Webchat plus sechs weitere Navigationsbereiche (§07: Dashboard, Policies, Model Routes, Audit, API Keys, Organisation) mit Rule Builder, Versionsvergleich, Simulation, Freigabe, Export, WCAG 2.2 AA und zwei Sprachen (§07) in zwei Wochen durch Backend-lastige Entwickler.
6. **Vorlaufzeiten fehlen.** Unabhängiger Pentest (Buchung, Durchführung, Bericht, Nachtest), Providerverträge und juristische Prüfung (LEG-01) stehen in Woche 13–16, müssen aber Wochen vorher angestossen werden (Annahme). «Echte Adapter nur nach Freigabe» (§12) setzt die Providerprüfung spätestens für den ersten echten Provideraufruf voraus; die Adapter selbst stehen in S3 und lassen sich bis dahin nur gegen den Fake Provider entwickeln (§11).
7. **Offene Auftraggeber-Entscheide liegen auf dem kritischen Pfad.** IdP und Hosting sind unbestätigt (Master v0.2 «Entscheidungen, die der Auftraggeber noch bestätigen muss»), S1 beginnt in Woche 3 mit OIDC.
8. **Discovery kann den Scope kippen.** Verlangen Pilotkunden Rückführung der Platzhalter, Streaming, Dateien oder On-Prem, ändert sich der MVP; die Roadmap hat dafür keinen Puffer und kein Entscheidungsgate nach S0 mit Neuplanung.
9. **On-Prem-Scope ungeklärt** (GAP-B28).
10. **Testausführung.** Release Gates verlangen T16–T20; dafür fehlt die Infrastruktur (GAP-B24).

*Einschätzung (Annahme, keine Messung):* 12–16 Wochen sind für einen bewusst verkleinerten Pilotumfang denkbar (API und einfacher Webchat, eine externe Route, Administration über wenige Masken oder Konfiguration, nur Managed SaaS). Für alle Must-Anforderungen inklusive vollständigem Admin-UI und On-Prem halten wir den Zeitraum mit dieser Teamgrösse für nicht erreichbar. Eine belastbare Zahl gibt es erst nach Spike und Ticket-Schätzung.

**GAP-B35 — Team, Bereitschaft, Kompetenzen (mittel).**
- Zwei Entwickler decken Backend, ML-Evaluation, Frontend mit Barrierefreiheit, Plattform/IaC, Datenbank, QA und Dokumentation ab; ML-Evaluation ist in der Teamannahme nicht genannt.
- RTO ≤ 4 h, 99.5 % und «unverzüglich informieren» (§04, §08) verlangen Bereitschaft, die zwei Personen neben der Entwicklung nicht dauerhaft leisten können. Der Betrieb während des Pilots ist nicht geplant.
- «Unabhängiger Security-Review» (§10) braucht eine Person ausserhalb des Entwicklerpaars; «punktuell» reicht dafür nur mit fest reservierten Terminen.
- Ausfallrisiko: Fällt eine von zwei Personen aus, steht das Projekt.
- *Empfehlung:* Servicezeiten für den Pilot festlegen, Review-Termine und Pentest früh buchen, ML-Evaluation als Rolle benennen. *Entscheider:* Auftraggeber. *Backlog-Folge:* OPS-01 (Bereitschaft), Projektplan.

## 8. Top 10 — vor Implementierungsstart zu entscheiden

| Rang | Befund | Zu entscheiden | Warum vor dem Start |
|---|---|---|---|
| 1 | GAP-B08 | Was ist ein freigegebener Low-Risk-Anwendungsfall, und wie wird ein Request zugeordnet? | Bestimmt Datenmodell, Policy-Engine und ob normale Texte passieren. |
| 2 | GAP-B01 (+B02) | Konversations- und Platzhaltermodell | Prägt API-Vertrag, Transformer und Webchat; nachträglich nicht ohne Bruch änderbar. |
| 3 | GAP-B04 | Legende und Rückführung auf dem Endgerät: ja/nein | Entscheidet über den Produktnutzen; in der Discovery testbar. |
| 4 | GAP-B14 (+B15) | Grössenlimit des Pilots, Chunking, Latenzziele je Grössenklasse | Bestimmt Hardware, Kosten und Klassifizierer-Design. |
| 5 | GAP-B16 | Definition der Verfügbarkeit, Servicezeiten, Redundanz | Bestimmt Infrastruktur und vertragliche Zusagen. |
| 6 | GAP-B13 (+B12) | Bedeutung der Schwellen; Entscheidkontext im Audit | Policy-Format und Audit-Schema sind sonst nicht implementierbar. |
| 7 | GAP-B21 (+B22) | Output-Policy und Zielwert für die Durchlassquote | Bestimmt Output-Filter und Abnahmekriterien. |
| 8 | GAP-B06 (+B07) | API-Kompatibilitätsprofil und vollständiger Fehlervertrag | OpenAPI ist «verbindlicher Vertrag, vor Implementation Review» (§06). |
| 9 | GAP-B33 (+B25, B27) | Audit-Zustandsmodell, Löschbarkeit, RPO | Schema und Rollen der ersten Migration hängen davon ab. |
| 10 | GAP-B28 (+B34) | On-Prem im MVP ja/nein; Neuplanung der Roadmap | Bestimmt Umfang und Reihenfolge aller Sprints. |

Knapp dahinter, spätestens vor dem jeweiligen Ticket: GAP-B23 (Sprach-Gate, vor PRIV-01), GAP-B32 (Budgetsemantik, vor COST-01), GAP-B10/B11 (Policy-Änderungen, vor POL-01).

## 9. Quellen

Alle abgerufen am 14.12.2026.

- **Q1** OpenAI Python SDK, Paketbeschreibung auf PyPI, Version 3.69.1 — Abschnitte «Usage», «Handling errors», «Retries», «Timeouts»: Responses API als primäre Schnittstelle; Zuordnung von Status 403 zu einer einzigen Ausnahmeklasse; zwei automatische Wiederholungen bei Verbindungsfehlern, 408, 409, 429, ≥ 500; Standard-Timeout 10 Minuten. https://pypi.org/project/openai/
- **Q2** OpenAI Python SDK, Quelltext `src/openai/_base_client.py` und `src/openai/_constants.py` (Branch `main`): Der Antwortheader `x-should-retry` (`true`/`false`) hat Vorrang vor dem Statuscode; ein `Retry-After` über 120 s (`MAX_RETRY_AFTER_DELAY`) beendet die Wiederholung; das SDK sendet `x-stainless-retry-count`; der Idempotency-Header ist im Basisclient nicht gesetzt (`_idempotency_header = None`), und `src/openai/_client.py` setzt ihn nicht; `DEFAULT_MAX_RETRIES = 2`, Standard-Timeout 600 s. Stand des Branch am Abrufdatum, nicht an eine Version gebunden. https://github.com/openai/openai-python/blob/main/src/openai/_base_client.py
- **Q3** OpenAI Python SDK, `src/openai/types/chat/completion_create_params.py` (Branch `main`): `max_tokens` als veraltet zugunsten von `max_completion_tokens` markiert und mit bestimmten Modellen nicht kompatibel. https://github.com/openai/openai-python/blob/main/src/openai/types/chat/completion_create_params.py
- **Q4** Ollama-Dokumentation «Context length»: Standard-Kontextlänge nach VRAM (unter 24 GiB 4k, 24–48 GiB 32k, ab 48 GiB 256k). https://docs.ollama.com/context-length
- **Q5** Ollama-Dokumentation «FAQ»: Standard-Kontextfenster dort pauschal mit 4096 Tokens angegeben (weicht von Q4 ab); Modelle bleiben standardmässig 5 Minuten geladen; 503 bei Überlast; `OLLAMA_MAX_QUEUE` Standard 512; `OLLAMA_NUM_PARALLEL` Standard 1 (ausser MLX); parallele Verarbeitung vervielfacht den Kontextspeicher; Modelle werden bei Speichermangel entladen und Requests eingereiht. https://docs.ollama.com/faq
- **Q6** lingua-language-detector 2.2.0, Paketbeschreibung auf PyPI: Hinweis, dass mehrere verbreitete Bibliotheken auf sehr kurzen Texten keine brauchbaren Ergebnisse liefern, und dass bei konfiguriertem Mindestabstand zwischen den Sprachen für kurze Texte meist «nicht bestimmbar» zurückgegeben wird. Dieselbe Beschreibung beansprucht für die Bibliothek selbst brauchbare Ergebnisse auch auf einzelnen Wörtern (Herstellerangabe, nicht nachgemessen). Die Bibliothek ist hier nur Beleg, keine Produktempfehlung; ihre Lizenz wurde nicht geprüft. https://pypi.org/project/lingua-language-detector/
- **Q7** Ollama-Modellbibliothek, Tags zu `qwen3`: `qwen3:4b` 2.5 GB, 256K Kontext; `qwen3:8b` 5.2 GB, 40K Kontext. https://ollama.com/library/qwen3/tags
- **Q8** Ollama-Dokumentation «Importing a model»: Import lokaler GGUF-Dateien per Modelfile (`FROM /path/to/file.gguf`, `ollama create`). https://docs.ollama.com/import
- **Q9** Ollama-API-Referenz «Generate a chat message», «Generate a response», «Usage», «Errors»: Parameter `logprobs`/`top_logprobs` und Option `num_ctx`; Antwortfeld `prompt_eval_count` (Anzahl Eingabetokens); das Verhalten bei einem Prompt, der länger ist als der Kontext, ist dort nicht beschrieben. https://docs.ollama.com/api/chat · https://docs.ollama.com/api/generate · https://docs.ollama.com/api/usage · https://docs.ollama.com/api/errors

Nicht geprüft und daher im Text als Annahme oder UNVERIFIZIERT gekennzeichnet: Verhalten der Ollama-Laufzeit bei Prompt-Überlänge, Verhalten anderer Client-SDKs als des Python-SDK bei Fehlern, Häufigkeit von `system`-Nachrichten in Integrationen, abgewandelte Platzhalter in Modellantworten, Token-pro-Byte-Verhältnis, Proxy-Timeouts, GPU-Ausstattung von CI-Runnern, Vorlaufzeiten für Pentest und Rechtsprüfung, Verhalten von Spracherkennung und Klassifizierer bei Mundart, Determinismus der lokalen Inferenz.

## 10. Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| E1 | Low-Risk-Anwendungsfälle für den Pilot (GAP-B08) | (a) wenige benannte Profile je Alias; (b) allgemeine Freigabe für nicht erkannten Inhalt; (c) alles Nichterkannte sperren | (a); die Profile aus der Discovery ableiten |
| E2 | Rückführung von Platzhaltern (GAP-B04) | (a) keine Hilfe; (b) Legende lokal im Client; (c) zusätzlich lokales Einsetzen auf Nutzeraktion | (b), sofern Auftraggeber und Privacy die lokale Legende nicht als «reversibles Mapping» einstufen; (c) nach Privacy-Prüfung; in der Demo testen |
| E3 | Konversationsmodell (GAP-B01) | (a) zustandslose Neuableitung; (b) versiegeltes Manifest beim Client; (c) transformierter Verlauf; (d) kein Verlauf | (a) als Basis plus (b) für den Webchat, vorbehältlich Privacy-Freigabe |
| E4 | Verfügbarkeitszusage im Pilot (GAP-B16) | (a) 99.5 % rund um die Uhr; (b) Servicezeiten mit Wartungsfenstern; (c) keine Zusage | (b) |
| E5 | Grössenlimit im Pilot (GAP-B14) | (a) 64 KiB wie Spec; (b) am Benchmark ausgerichtetes kleineres Limit | (b) |
| E6 | Output-Filter für Personen- und Kontaktdaten (GAP-B21) | (a) durchsetzen wie am Eingang; (b) nur markieren; (c) je Profil | (b) oder (c), mit Privacy abstimmen |
| E7 | Zielwert Durchlassquote (GAP-B22) | (a) Zielwert als Release Gate; (b) nur beobachten | (a), Wert nach Spike |
| E8 | On-Prem im MVP (GAP-B28) | (a) nur SaaS im MVP; (b) beides; (c) On-Prem zuerst | (a), vorbehältlich Discovery |
| E9 | Lizenzdurchsetzung On-Prem (GAP-B29) | (a) vertraglich; (b) Lizenzdatei mit Warnung; (c) Lizenzdatei mit Sperre | (b) |
| E10 | Budgeteinheit und Verhalten (GAP-B32) | (a) Tokens mit harter Sperre; (b) Geldbetrag als Schätzung mit Warnung; (c) beides | (c): Tokens verbindlich, Betrag informativ |
| E11 | Notfall-Rollback ohne zweite Freigabe (GAP-B11) | (a) immer vier Augen, dazu Notfallweg «sperren / Plattform-Mindestregeln» mit einer Person; (b) zusätzlich Reaktivierung der unmittelbar vorherigen Version ohne zweite Freigabe | (a); (b) nur mit Zustimmung von Security, eng befristet, mit Audit und Benachrichtigung |
| E12 | Roadmap (GAP-B34, B35) | (a) 12–16 Wochen mit verkleinertem Pilotumfang; (b) voller Must-Umfang mit Neuplanung nach Spike; (c) Team vergrössern | (a) oder (b) nach Spike entscheiden; Pentest und Rechtsprüfung sofort terminieren |
| E13 | Sprach-Gate (GAP-B23) | (a) strikt nach Wortlaut: unbestimmbare Sprache sperrt; (b) Urteil über den ganzen Request, kurze Nachrichten übernehmen die Sprache des Verlaufs; (c) Sperre nur bei sicher erkannter nicht unterstützter Sprache | (b); (c) nur mit Zustimmung von Security, weil es eine Fail-closed-Regel aufweicht |
| E14 | Deterministischer Egress-Recheck ohne zweiten Modelllauf (GAP-B15) | (a) zweiter Modelllauf (naheliegende Lesart von «unabhängig» und «sensible Kontexte»); (b) Regeln plus exakte Suche, Verzicht auf die zweite Prüfung «sensibler Kontexte» | (b) nach Messung im Spike und mit Zustimmung von Security; Restrisiko ausweisen |

Rechtlich zu prüfen (kein Rechtsrat, technischer Entwurf): Einordnung eines clientgehaltenen Manifests mit schlüsselgebundenen Digests (GAP-B01), Auflösung der Akteur-Referenz und Auskunft (GAP-B26), Löschnachweis, Fristen und Legal Hold (GAP-B25), Provider-Request-ID als Metadatum (GAP-B20), Informationspflicht bei nur als Obergrenze bestimmbarem Vorfallumfang (GAP-B30).

## 11. Auswirkungen auf das Backlog

Vorläufige Vorschläge; endgültige Ticket-IDs vergibt der Integrator.

**Neue Arbeitspakete**
- **Spike «Local AI» vorziehen (S0, ohne Abhängigkeiten):** Messreihen Grösse × Entitätenzahl, Streuung bei identischer Eingabe, Kaltstart, Parallelität, Kapazität je GPU. Liefert die Grundlage für GAP-B01, B12, B14, B15, B16.
- **Benchmark-Datensatz als eigenes Ticket vor PRIV-01:** Strata Kurztext, Chatverlauf, Code, Tabelle, Mundart; zweites Holdout «unkritische Alltagstexte» (GAP-B22, B24).
- **Konversations- und Platzhaltermodell** (ADR, dann Ticket vor PRIV-02): GAP-B01 bis B03.
- **API-Kompatibilitätsprofil und Fehlerkatalog** (Teil von API-01, vor OpenAPI-Review): GAP-B06, B07, B09, B19.
- **Anwendungsfallprofile und Alias-Modell** (Datenmodell, POL-01): GAP-B08.
- **Audit-Zustandsmodell, Abgleichjob, Löschabschnitte, Lösch-Ledger** (AUD-01 erweitern, ADR-006): GAP-B25, B27, B33.
- **Diagnose-Allowlist und Supportprozess**: GAP-B20, B31.
- **Betriebsproben mit synthetischen Testwerten und Incident-Runbook**: GAP-B30.
- **Budget: Reservation, Schätzung, Preistabelle** (COST-01 aufteilen): GAP-B32, B36.
- **On-Prem-Epic** ausserhalb des MVP (Paket, Signaturprüfung, Modellimport, lokaler IdP und Secret Store, Lizenzdatei, Support-Bundle, Upgrade-Test): GAP-B17, B28, B29.

**Änderungen an bestehenden Tickets**
- PRIV-01: Abhängigkeit von API-01 lösen; Grössenklassen und Streuungsmessung in den Benchmark; Sprach-Gate (GAP-B23).
- PRIV-02: Egress-Recheck festlegen — deterministische Prüfung als Änderungsvorschlag, Zustimmung Security nötig (GAP-B15, E14); Verhalten bei Recheck-Treffer; Regeln für Platzhalter in Client-Text.
- PRIV-03: Output-Aktionstabelle und «am Eingang gesehen»-Menge; abgewandelte Platzhalter; abgeschnittene Antworten (GAP-B21).
- POL-01: Vergleich «Lockerung», Scope-Vorrang, Schwellen-Semantik (GAP-B11, B13).
- ROUTE-01: Abgrenzung «nicht gesendet», Timeouts, Circuit Breaker, Sperrstatus vor Versand (GAP-B10, B18).
- UI-01: Legende, Sperrhinweis mit Nachrichtenindex, Session-Erneuerung (GAP-B04, B05); Umfang neu schätzen.
- OPS-01: SLI-Messung, Warmlauf und Readiness, Drain-Zeit, Wiederherstellung auf Zeitpunkt (GAP-B15, B16, B27, B33).
- QA-01: teilen in früh (Datensätze, Stub-Klassifizierer, GPU-Läufe) und spät (DAST, Pentest); Pentest früh buchen.
- LEG-01: früh starten; Providerprüfung vor S3.

**Erweiterungen der Testmatrix (Vorschlag)**
- T01/T18: Mehrrunden-Fixtures mit stabiler Platzhalterzuordnung.
- T04: legitime Ausgaben bleiben erhalten (Negativfälle); abgewandelte Platzhalter; abgeschnittene Antwort mit angeschnittenem Wert.
- T01/T04 gemeinsam: Eine in Runde n freigegebene Antwort wird in Runde n+1 als Verlauf nicht unerwartet gesperrt.
- T09: Sperre während laufendem Request; Rollback-Regel.
- T10: kein Doppelversand durch Client-SDK nach Fehlern mit Providerkontakt.
- T12: Restore nach Löschung wendet das Lösch-Ledger an.
- T14: Absturz und Deployment während laufender Requests; Abgleichjob.

**ADR-Kandidaten (Nummern vergibt der Integrator):** Konversations- und Platzhaltermodell; Langtext-Strategie; Verfügbarkeits-SLI und Degradationsverhalten; Output-Policy; API-Kompatibilitätsprofil und Fehlervertrag; Sprach-Gate; Budget und Reservation; Diagnose-Metadaten. Zu ergänzen: ADR-003 (Speicherbudgets, Warmlauf), ADR-006 (Zustandsmodell, Löschabschnitte, RPO), ADR-008 (Lizenz, Updates, IdP und Secret Store offline).
