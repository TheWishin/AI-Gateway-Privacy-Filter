# Lokaler Klassifikator: Port-Vertrag `LocalClassifier`

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §03 (Detector-Port, Verarbeitungsstrategie, Fail closed), §04 (Audit und Fehler), §06 (Fehlervertrag), §08 (Local AI Deployment), §10 (T03, T16–T20); Charter H3, H4; INV-LAI-01 bis -10; GAP-LAI-04, -07, -09

Grundlage ist `docs/architecture/lokale-ki-architektur.md` (Abschnitte 9, 12, 14). Dieses Dokument macht aus der dortigen Skizze einen implementierbaren Vertrag für `packages/privacy`. Ausgabeschema und Prüfkette V01–V12 stehen in `ausgabeschema-und-validierung.md`; Zitat-Auflösung, Aufteilung langer Texte, Zeitlimits und Zusammenführung sind eigene Arbeitspakete dieses Teilbereichs und werden hier nur über ihre Schnittstelle angesprochen.

## 1. Begriffe und Schichten

| Schicht | Ort (Annahme) | Aufgabe in einem Satz |
|---|---|---|
| Engine | `packages/privacy` (Kern) | ruft den Port auf, vereinigt mit Regeltreffern, entscheidet, transformiert |
| Port | `packages/privacy/ports/classifier.py` | Typen dieses Dokuments, Protokoll `LocalClassifier`, Port-Wächter |
| Port-Implementierung | `packages/privacy/classifier/` | Chunk-Plan, Prompt, Prüfkette, Zitat-Auflösung; seiteneffektfrei bis auf den Adapteraufruf |
| Adapter | `packages/privacy/adapters/` mit Importverbot aus dem Kern | Transport zu genau einer Runtime (Ollama, OpenAI-kompatibel, z. B. `llama-server`) |

Regeln:

1. Der Kern importiert nie einen Adapter. Die Verdrahtung geschieht im Gateway beim Start (Charter H3). Prüfbar mit einer Importregel in der CI (Annahme: Werkzeug wie import-linter, Wahl im Paket Repo-Struktur).
2. Ein Aufruf von `classify` gilt genau einem normalisierten Textfeld (eine Chat-Nachricht oder die Antwort des Anbieters) in der Analyseansicht mit Offset-Mapping (§03 Detektion). Die Rückabbildung auf das Original bleibt in der Engine (INV-LAI-02).
3. Für Demo D1 (Charter §13) gilt derselbe Vertrag; nur der Ollama-Adapter wird gebaut. Ohne zugeschalteten Klassifikator ruft die Engine den Port nicht auf, und die Namensheuristik ist kein `LocalClassifier` (Annahme).

## 2. Typen (Python-Skizze, Pydantic v2)

Alle Modelle: `strict=True`, `extra="forbid"`, `frozen=True`. Strikt heisst: kein Umwandeln, `"input"` ist kein `Direction.INPUT`, `1.0` keine Ganzzahl.

```python
from __future__ import annotations
from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, ClassVar, Literal, Protocol
from pydantic import BaseModel, ConfigDict, Field, model_validator

STRICT = ConfigDict(strict=True, extra="forbid", frozen=True)
Sha256 = Annotated[str, Field(pattern=r"^sha256:[0-9a-f]{64}$")]
Label = Annotated[str, Field(pattern=r"^[A-Za-z0-9._+-]{1,64}$")]

class Category(StrEnum):  # data classes of Master v0.2 §03 without UNKNOWN
    PERSON = "PERSON"; CONTACT = "CONTACT"; FINANCIAL = "FINANCIAL"; CH_ID = "CH_ID"
    SECRET = "SECRET"; HIGH_RISK = "HIGH_RISK"; CONFIDENTIAL = "CONFIDENTIAL"
class RiskFlag(StrEnum):  # document-level signal without span
    HEALTH = "HEALTH"; SOCIAL_AID = "SOCIAL_AID"; BIOMETRIC = "BIOMETRIC"
    CRIMINAL = "CRIMINAL"; POSSIBLE_INJECTION = "POSSIBLE_INJECTION"
class Direction(StrEnum): INPUT = "input"; OUTPUT = "output"
class Language(StrEnum): DE = "de"; EN = "en"; FR = "fr"; IT = "it"
class Source(StrEnum): LLM = "llm"; NER = "ner"
class MatchLevel(StrEnum):  # TOKENIZER = encoder offsets (NER only)
    EXACT = "exact"; WHITESPACE = "whitespace"; NFKC_CASEFOLD = "nfkc_casefold"; TOKENIZER = "tokenizer"
class RuntimeKind(StrEnum):
    OLLAMA = "ollama"; LLAMA_SERVER = "llama_server"; OPENAI_COMPATIBLE = "openai_compatible"

class ClassificationContext(BaseModel):  # no tenant, actor or request data
    model_config = STRICT
    direction: Direction
    allowed_categories: frozenset[Category] = Field(min_length=1)
    allowed_risk_flags: frozenset[RiskFlag]
    languages: tuple[Language, ...] = Field(min_length=1, max_length=4)
    max_input_chars: int = Field(ge=1, le=65_536)
    deadline_monotonic: float = Field(gt=0)  # absolute, time.monotonic() in seconds

class Span(BaseModel):  # code points into the normalized text, half-open
    model_config = STRICT
    start: int = Field(ge=0)
    end: int = Field(ge=1)
    @model_validator(mode="after")
    def _non_empty(self) -> Span:
        if self.end <= self.start: raise ValueError("span_empty_or_inverted")
        return self

class Candidate(BaseModel):
    model_config = STRICT
    category: Category
    span: Span
    source: Source
    match_level: MatchLevel
    segment_index: int = Field(ge=0, le=1_023)
    calibrated_score: float | None = Field(default=None, ge=0.0, le=1.0)
    @model_validator(mode="after")
    def _source_rules(self) -> Candidate:
        if self.source is Source.LLM and self.calibrated_score is not None:
            raise ValueError("llm_score_forbidden")
        if (self.source is Source.NER) != (self.match_level is MatchLevel.TOKENIZER):
            raise ValueError("match_level_source_mismatch")
        return self

class Coverage(BaseModel):
    model_config = STRICT
    text_len: int = Field(ge=1, le=65_536)
    segments: tuple[Span, ...] = Field(min_length=1, max_length=1_024)  # chunk cores
    prompt_tokens: int = Field(ge=0)
    completion_tokens: int = Field(ge=0)
    @model_validator(mode="after")
    def _gapless(self) -> Coverage:
        pos = 0
        for seg in self.segments:
            if seg.start != pos: raise ValueError("coverage_gap_or_overlap")
            pos = seg.end
        if pos != self.text_len: raise ValueError("coverage_incomplete")
        return self

class StagePin(BaseModel):
    model_config = STRICT
    source: Source
    model_release: Label
    model_digest: Sha256
    runtime: RuntimeKind
    runtime_version: Label
    runtime_image_digest: Sha256
    inference_profile: Label  # sampling, context and limit parameters
    output_schema_version: int | None = Field(default=None, ge=1, le=255)
    prompt_version: Label | None = None
    @model_validator(mode="after")
    def _llm_needs_prompt(self) -> StagePin:
        pinned = self.prompt_version is not None and self.output_schema_version is not None
        if (self.source is Source.LLM) != pinned: raise ValueError("prompt_schema_pin_mismatch")
        return self

class Provenance(BaseModel):
    model_config = STRICT
    detector_id: Label
    manifest_digest: Sha256  # approved release manifest
    stages: tuple[StagePin, ...] = Field(min_length=1, max_length=2)  # at most one pin per source
    @model_validator(mode="after")
    def _one_pin_per_source(self) -> Provenance:
        if len({s.source for s in self.stages}) != len(self.stages): raise ValueError("stage_source_duplicate")
        return self

class DetectionResult(BaseModel):  # contains no text, no quote, no model output
    model_config = STRICT
    candidates: tuple[Candidate, ...] = Field(max_length=4_096)
    risk_flags: frozenset[RiskFlag]
    coverage: Coverage
    provenance: Provenance
    @model_validator(mode="after")
    def _consistent(self) -> DetectionResult:
        keys = [(c.span.start, c.span.end, c.category, c.source) for c in self.candidates]
        if keys != sorted(keys) or len(set(keys)) != len(keys): raise ValueError("candidates_not_canonical")
        for c in self.candidates:
            if c.span.end > self.coverage.text_len or c.segment_index >= len(self.coverage.segments):
                raise ValueError("candidate_out_of_range")
        if not {c.source for c in self.candidates} <= {s.source for s in self.provenance.stages}:
            raise ValueError("candidate_source_unpinned")
        return self

# Text-bearing objects are plain dataclasses without repr: a ValidationError would echo the input.
@dataclass(frozen=True, slots=True, repr=False)
class InferenceRequest:
    system_prompt: str
    user_content: str  # delimited model input, built by the port implementation
    output_schema: bytes  # pinned JSON Schema file, byte-identical
    max_output_tokens: int
    context_tokens: int
    deadline_monotonic: float  # absolute, time.monotonic() in seconds

@dataclass(frozen=True, slots=True, repr=False)
class InferenceEnvelope:
    raw_output: bytes
    done: bool
    finish_reason: Literal["stop", "length", "unknown"]
    prompt_tokens: int
    completion_tokens: int

class InferenceAdapter(Protocol):
    async def infer(self, request: InferenceRequest) -> InferenceEnvelope: ...

DETAIL_CODES: frozenset[str] = frozenset({"ENVELOPE_INCOMPLETE", "FINISH_REASON_UNKNOWN", "OUTPUT_LIMIT_REACHED",
    "JSON_TRUNCATED", "TYPE_NOT_ALLOWED", "LIMIT_EXCEEDED", "VALIDATOR_FAULT"})  # excerpt; closed list, section 3 rule 4

class ClassifierError(Exception):  # stable code only; never text, quotes or runtime messages
    code: ClassVar[str] = "CLASSIFIER_ERROR"
    outcome: ClassVar[Literal["block", "unavailable"]] = "unavailable"
    def __init__(self, detail: str | None = None) -> None:
        if detail is not None and detail not in DETAIL_CODES: raise ValueError("detail must be a fixed code")
        self.detail = detail
        super().__init__(self.code if detail is None else f"{self.code}:{detail}")

class ClassifierTimeout(ClassifierError): code = "TIMEOUT"
class ClassifierUnavailable(ClassifierError): code = "UNAVAILABLE"
class ClassifierOverloaded(ClassifierError): code = "OVERLOADED"
class ClassifierResourceExhausted(ClassifierError): code = "RESOURCE_EXHAUSTED"
class ModelPinMismatch(ClassifierError): code = "MODEL_PIN_MISMATCH"
class ContractViolation(ClassifierError): code = "CONTRACT_VIOLATION"
class InvalidModelOutput(ClassifierError): code, outcome = "INVALID_OUTPUT", "block"
class IncompleteCoverage(ClassifierError): code, outcome = "INCOMPLETE_COVERAGE", "block"
class UnresolvableSpan(ClassifierError): code, outcome = "UNRESOLVABLE_SPAN", "block"
class InputTooLong(ClassifierError): code, outcome = "INPUT_TOO_LONG", "block"
class InputNotAnalyzable(ClassifierError): code, outcome = "INPUT_NOT_ANALYZABLE", "block"

class LocalClassifier(Protocol):
    async def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        """Return a complete result or raise ClassifierError. No partial results."""
        ...
```

### 2.1 Feldtabelle und Wertebereiche

| Typ.Feld | Wertebereich | Bedeutung / Herkunft |
|---|---|---|
| `text` (Argument) | 1 bis `max_input_chars` Codepoints, Analyseansicht, ohne einzelne Surrogate | §03 «nur normalisierte Textfelder»; leere Felder ruft die Engine nicht auf (leerer Text am Port: `ContractViolation`) |
| `Context.direction` | `input`, `output` | Prüfung der Anfrage oder der Antwort (§03 Schritt 6) |
| `Context.allowed_categories` | nicht leere Teilmenge der 7 Kategorien | §03 «erlaubte Kategorien»; aus der effektiven Policy der Route |
| `Context.allowed_risk_flags` | Teilmenge der 5 Signale, darf leer sein | Annahme A3 aus `ausgabeschema-und-validierung.md` |
| `Context.languages` | 1 bis 4 aus `de`, `en`, `fr`, `it` | **Annahme:** von der Engine bestimmt; nur zur Auswahl synthetischer Prompt-Beispiele |
| `Context.max_input_chars` | 1 bis 65'536 | Klassifikationslimit unter dem Bodylimit (Architektur Abschnitt 7, Option L1) |
| `Context.deadline_monotonic` | > 0, absolute monotone Zeit in Sekunden (`time.monotonic()`) | Gesamt-Deadline inkl. Queue und Wiederholung; Startwert vom Paket Ausfallverhalten. Gleicher Name und gleiche Einheit wie Architektur Abschnitt 14; D1: `gw_privacy.types.ClassificationContext.deadline_monotonic`, optional (`None`: nur das Zeitlimit des Detektors), aus dem Zeitbudget der Anfrage (`gw_privacy.budget`) |
| `Span.start`, `.end` | `0 <= start < end <= len(text)` | halboffen, Codepoints (Charter §10 Ziffer 7) |
| `Candidate.category` | 7 Kategorien | Datenklassen §03 ohne `UNKNOWN`, gleich dem Ausgabeschema (dort A2) |
| `Candidate.source` | `llm`, `ner` | Regeltreffer laufen nicht durch diesen Port |
| `Candidate.match_level` | `exact`, `whitespace`, `nfkc_casefold` (LLM); `tokenizer` (NER) | Stufe der Zitat-Leiter; Kennzahl für Übermarkierung |
| `Candidate.segment_index` | 0 bis 1'023, kleiner als Anzahl Segmente | Chunk, in dem aufgelöst wurde |
| `Candidate.calibrated_score` | `None` oder 0.0 bis 1.0; bei `llm` immer `None` | GAP-LAI-07: LLM-Treffer zählen schwellenunabhängig (INV-LAI-08) |
| `Coverage.segments` | 1 bis 1'024 lückenlose Kernintervalle | INV-LAI-03 |
| `Coverage.prompt_tokens`, `.completion_tokens` | ≥ 0, Summen über alle Segmente | technische Kennzahl, kein Audit-Feld |
| `DetectionResult.candidates` | höchstens 4'096, kanonisch sortiert, ohne Doppel | Determinismus des Resultats |
| `Provenance.stages` | 1 bis 2, höchstens ein Pin je `source`; jede Kandidatenquelle hat einen Pin | INV-LAI-09 |
| `StagePin.*` | siehe Abschnitt 4 | INV-LAI-09 |

**Änderungsvorschlag ÄV-PC-01:** `request_id` aus der Architekturskizze (Abschnitt 14) entfällt im Kontext. Die Engine kennt die Request-ID ohnehin und schreibt Log und Kennzahl ausserhalb des Ports. Damit hält der Kontext den Wortlaut von §03 ein und kann keine Korrelationsdaten an den Adapter durchreichen.

**Änderungsvorschlag ÄV-PC-02:** Der feinere `EntityType` der Skizze (`EMAIL`, `IBAN`, `ORG` …) wird am Port durch die 7 Kategorien ersetzt, konsistent mit dem Ausgabeschema (dort OP-2). Feinere Typen kämen mit einer neuen `output_schema_version`.

**Änderungsvorschlag ÄV-PC-03:** Gegenüber Architektur Abschnitt 9 und 14 kommen `InputTooLong` (dort unter `InputNotAnalyzable`) und `ContractViolation` hinzu. Eine Lücke in einem fertigen `DetectionResult` ist ein Fehler im eigenen Code und wird `ContractViolation` (Störung, zählt für den Schutzschalter); INV-LAI-03 nennt dafür `IncompleteCoverage`. Eine Lücke im Chunk-Plan meldet die Port-Implementierung weiterhin als `IncompleteCoverage`.

## 3. Fehlertaxonomie

Jeder Fall ist fail closed: kein Egress, im Ausgabepfad keine Auslieferung. Der Port-Wächter wandelt jede andere `Exception` in `ContractViolation` um (`raise … from None`); Ausnahmen sind `TimeoutError` der Deadline (wird `ClassifierTimeout`) und `asyncio.CancelledError` (wird unverändert weitergereicht, die Engine sendet nichts).

| Fall | Erkannt durch | Fehlerklasse (`detail`) | Engine-Verhalten | HTTP (Festlegung im Fehlerkatalog) | Audit `status` / `reason_code` (Vorschlag) | Wiederholung | Schutzschalter |
|---|---|---|---|---|---|---|---|
| Timeout | Deadline überschritten; Abbruch auch zur Runtime | `ClassifierTimeout` | kein Egress | 503 `PRIVACY_UNAVAILABLE` | `privacy_unavailable` / `detector_timeout` | keine (Budget verbraucht) | zählt |
| Nicht erreichbar | Verbindungsfehler oder Reset vor Antwortbeginn, Redirect, HTTP 5xx ausser 500 und 503, vollständige Antwort mit `done` falsch oder unbekanntem Abschlussgrund (V01) | `ClassifierUnavailable` (`ENVELOPE_INCOMPLETE`, `FINISH_REASON_UNKNOWN`) | kein Egress | 503 | `privacy_unavailable` / `detector_unavailable` | 1× nur bei Transportfehler, innerhalb der Deadline | zählt |
| Überlast | volle Gateway-Queue, HTTP 503/429 der Runtime, offener Schutzschalter | `ClassifierOverloaded` | kein Egress, sofort | 503 mit `Retry-After` (ÄV-FK-06) | `privacy_unavailable` / `detector_unavailable` | keine im Gateway | zählt nicht |
| Ressourcen erschöpft | HTTP 500, Abbruch nach Antwortbeginn (Architektur Abschnitt 9) | `ClassifierResourceExhausted` | kein Egress, Alarm | 503 | `privacy_unavailable` / `detector_unavailable` | keine | zählt |
| Schemafehler | Prüfkette V03–V12 ohne die (T)-Codes | `InvalidModelOutput` (Code aus V03–V12) | BLOCK | 403 `POLICY_BLOCKED`, `reason: NOT_ANALYZABLE` (API-ABW-24) | `blocked_input` / `uncertain_classification` | nie | zählt nicht, Alarm ab Schwelle |
| Unvollständig | T-1 bis T-5, `prompt_tokens` ≠ Vorabzählung, Lücke im Chunk-Plan, mehr als 4'096 Kandidaten (vor dem Bau des Resultats geprüft) | `IncompleteCoverage` (`OUTPUT_LIMIT_REACHED`, `INPUT_TRUNCATED`, `LIMIT_EXCEEDED`, …) | BLOCK | wie Schemafehler | `blocked_input` / `uncertain_classification` | nie | zählt nicht |
| Nicht auflösbares Zitat | Zitat-Auflösung | `UnresolvableSpan` | BLOCK | wie Schemafehler | `blocked_input` / `uncertain_classification` | nie | zählt nicht |
| Überlänge | `len(text) > max_input_chars`, vor jedem Adapteraufruf | `InputTooLong` | BLOCK ohne Modellaufruf | Vorschlag 413 `PAYLOAD_TOO_LARGE` (OP-PC-02) | `rejected` / `limit_exceeded` | nie | zählt nicht |
| Nicht analysierbar | keine zulässige Chunk-Grenze (z. B. langer Base64-Block) | `InputNotAnalyzable` | BLOCK | 403 `NOT_ANALYZABLE` | `blocked_input` / `encoded_content_unanalyzable` | nie | zählt nicht |
| Pin-Abweichung | Readiness oder Antwort der Runtime | `ModelPinMismatch` | Dienst nicht bereit | 503 | `privacy_unavailable` / `detector_unavailable` | keine | öffnet sofort |
| Vertragsbruch | Port-Wächter: `DetectionResult` ungültig, fremde Ausnahme, `VALIDATOR_FAULT` | `ContractViolation` | kein Egress, Alarm | 503 | `privacy_unavailable` / `detector_invalid_result` | keine | zählt |

Regeln:

1. Im Ausgabepfad (`direction="output"`) führt jeder Fall zu `blocked_output` / `output_filter_failed` (Regel 9 in `audit-ereignisse.md`); die Antwort wird zurückgehalten.
2. `outcome="block"` ist ein Inhaltsurteil, `outcome="unavailable"` eine Störung. Nur Störungen dürfen dem Client eine Wiederholung nahelegen.
3. **Annahme / Widerspruch:** `audit-ereignisse.md` führt `detector_invalid_result` unter `privacy_unavailable`, `ausgabeschema-und-validierung.md` behandelt ungültige Modellausgaben als Block (403). Dieser Vorschlag löst das so: Modellausgabe unbrauchbar → `uncertain_classification` (existiert bereits), `detector_invalid_result` nur für Vertragsbrüche im eigenen Code. Entscheid OP-PC-01.
4. `detail` stammt aus einer festen Codeliste (Codes der Prüfkette V01–V12 und die Codes der Spalte «Fehlerklasse» oben). Freitext, Feldnamen aus der Modellausgabe und Meldungen der Runtime sind verboten (INV-LAI-04).

## 4. Gepinnte Versionsfelder

| Feld | Quelle der Wahrheit | Geprüft | `DetectionResult` | Log | Kennzahl-Label | Audit |
|---|---|---|---|---|---|---|
| `model_release` | Freigabemanifest im Repo | Start | `provenance.stages[].model_release` | ja | ja (begrenzte Werte) | über `engine_release` |
| `model_digest` (SHA-256 der Modelldatei bzw. von Ollama gemeldeter Digest; ob beide übereinstimmen, klärt M2) | Manifest | Start und Readiness gegen Runtime | `stages[].model_digest` | ja | nein | über `engine_release` |
| `runtime`, `runtime_version` | Manifest | Start | `stages[].runtime`, `.runtime_version` | ja | `runtime` ja | über `engine_release` |
| `runtime_image_digest` | Manifest, Compose-Datei | Deployment (Image per Digest) | `stages[].runtime_image_digest` | ja | nein | über `engine_release` |
| `output_schema_version` | Schemadatei im Repo | Start: Adapter und Prüfer lesen dieselbe Datei | `stages[].output_schema_version` | ja | nein | über `engine_release` |
| `prompt_version` | Prompt-Datei im Repo | Start | `stages[].prompt_version` | ja | nein | über `engine_release` |
| `inference_profile` (**Annahme**) | Manifest: Temperatur, Seed, Kontext, Ausgabelimit-Regel, Thinking aus, `truncate`/`shift` aus | Start | `stages[].inference_profile` | ja | nein | über `engine_release` |
| `manifest_digest` | Digest der kanonischen Manifestdatei | Start | `provenance.manifest_digest` | ja | nein | über `engine_release` |

Regeln:

1. Das Audit erhält keine neuen Felder. `engine_release` (bereits Pflichtfeld in `audit-event.schema.json`) bezeichnet eine Engine-Version, deren Manifest alle Pins enthält. **Annahme:** Jede Änderung eines Pins erzwingt ein neues `engine_release`. Damit bleibt jede Entscheidung rekonstruierbar (T20), ohne Modelldetails je Ereignis zu speichern.
2. Die Werte in `DetectionResult.provenance` setzt die Port-Implementierung aus dem geladenen Manifest, nie aus der Antwort der Runtime oder des Modells.
3. Weicht der von der Runtime gemeldete Digest beim Start oder bei der Readiness ab, ist der Dienst nicht bereit (`ModelPinMismatch`). Ob die Runtime den Digest auch je Antwort liefert, ist je Runtime offen (vom separaten Spike zu liefern); bis dahin gilt die periodische Readiness-Prüfung.
4. Kein automatischer Modelldownload: Der Adapter kennt keinen Pull-Befehl; ein fehlendes Modell ist `ModelPinMismatch` (§03).

## 5. Invarianten

| ID | Invariante | Prüfbarer Testgedanke |
|---|---|---|
| INV-PC-01 | Ein Aufruf liefert ein vollständiges `DetectionResult` oder wirft `ClassifierError`. Kein Teilresultat, kein Default «keine Treffer». | Fake-Adapter scheitert beim zweiten von drei Chunks → Ausnahme, kein Resultat; Engine sendet nichts an den Fake Provider. |
| INV-PC-02 | Der Kontext enthält keine Tenant-, Actor-, Team-, Request- oder Schlüsseldaten. | Test vergleicht `ClassificationContext.model_fields` mit der Allowlist aus 2.1; `tenant_id=…` scheitert an `extra="forbid"`. |
| INV-PC-03 | Der Adapter erhält nur `InferenceRequest`; dessen Felder sind abschliessend. | Fake-Runtime zeichnet den Request auf; Schlüssel des Bodys gegen Allowlist; Canary in Tenant-Name und Actor-Namen erscheint in keinem gesendeten Byte. |
| INV-PC-04 | Kein Provider-Token und kein Gateway-Schlüssel erreicht Adapter oder Runtime. | Provider-Schlüssel als offensichtlich unechter Canary konfiguriert; Header und Body aller Runtime-Requests enthalten ihn nicht. |
| INV-PC-05 | Keine Tools: Request ohne `tools`/`functions`; meldet die Runtime trotzdem einen Tool-Aufruf, setzt der Adapter `finish_reason="unknown"` (V01, `ClassifierUnavailable`). | Fake-Runtime liefert `tool_calls` → `FINISH_REASON_UNKNOWN`, kein Egress; Request-Mitschnitt ohne Tool-Felder. |
| INV-PC-06 | Netz nur zur konfigurierten internen Adresse: feste Basisadresse, keine Redirects, keine Proxy-Variablen aus der Umgebung. Während `classify` kein Zugriff auf Datenbank oder Dateisystem; Prompt, Schema und Manifest werden beim Start geladen. | Konfiguration mit öffentlichem Host → Start verweigert; Fake antwortet 302 → `ClassifierUnavailable`; gesetztes `HTTPS_PROXY` wird nicht benutzt; Audit-Hook (`sys.addaudithook`) meldet während `classify` kein `open` und keinen Socket ausser zum Fake. |
| INV-PC-07 | Kein Zustand zwischen Aufrufen: kein Verlauf, kein Sitzungs- oder Kontextfeld, Runtime-Cache aus, keine veränderlichen Attribute im Port-Objekt. | Gleicher Text vor und nach anderen Texten (andere Tenants simuliert) → identisches Resultat; Request ohne `context`/Sitzungs-ID, mit Cache-Schalter aus; Snapshot der Objektattribute vor und nach dem Aufruf gleich (T18). |
| INV-PC-08 | Nur erlaubte Kategorien und Signale: `category ∈ allowed_categories`, `risk_flags ⊆ allowed_risk_flags`. | Fake-Ausgabe mit nicht erlaubter Kategorie → `InvalidModelOutput` (`TYPE_NOT_ALLOWED`). |
| INV-PC-09 | Spans liegen im Text, Segmente decken `[0, len(text))` lückenlos ab, jede Kandidatenquelle ist gepinnt. | Resultat mit Lücke, Span hinter Textende oder `ner`-Kandidat ohne NER-Pin → `ContractViolation` (ÄV-PC-03); Lücke im Chunk-Plan → `IncompleteCoverage`. |
| INV-PC-10 | `DetectionResult` und `ClassifierError` enthalten weder Text noch Zitat noch Modellausgabe. | Canary im Text und in der Fake-Ausgabe; `model_dump_json()`, `str()`, `repr()` und formatierter Traceback enthalten ihn nicht. |
| INV-PC-11 | Textführende Objekte (`InferenceRequest`, `InferenceEnvelope`) sind keine Pydantic-Modelle und haben keine `repr`. | `repr()` enthält keinen Canary; statische Prüfung, dass kein `BaseModel` ein Feld für Text hat. |
| INV-PC-12 | Überlänge sperrt vor jedem Adapteraufruf. | `len(text) = max_input_chars + 1` → `InputTooLong`, Aufrufzähler des Fake-Adapters bleibt 0. |
| INV-PC-13 | Die Deadline wird eingehalten; Abbruch erreicht die Runtime. | Fake-Runtime antwortet nie → Ausnahme spätestens Deadline plus Toleranz (Toleranz vom separaten Spike); Fake registriert Verbindungsabbruch. |
| INV-PC-14 | Provenienz entspricht dem Manifest; Abweichung macht den Dienst unbereit. | Fake-Runtime meldet anderen Digest → Readiness falsch, `classify` wirft `ModelPinMismatch`. |
| INV-PC-15 | LLM-Kandidaten tragen keinen Score; Selbstauskünfte des Modells (Konfidenz, `status`) sind nie Freigabegrund. | `Candidate(source=LLM, calibrated_score=0.9)` scheitert; `status: "complete"` mit Lücke im Chunk-Plan sperrt trotzdem. |
| INV-PC-16 | Der Port liefert nur Kandidaten; er erhält keine Regeltreffer und kann keine entfernen. | Signatur enthält keine Regeltreffer; Merge-Test (Paket Zusammenführung): Regeltreffer bleibt bei leerem Port-Resultat bestehen. |
| INV-PC-17 | Resultat ist kanonisch: sortiert, ohne Doppel, gleiche Eingabe ergibt byte-gleiches `model_dump_json()`. | Zwei Läufe mit deterministischem Fake → identische Bytes; unsortierte Liste → `ContractViolation`. |
| INV-PC-18 | Inhaltliche Fehler werden nie wiederholt, Transportfehler höchstens einmal innerhalb der Deadline. | Fake liefert Schemafehler → genau ein Runtime-Aufruf; Fake mit Verbindungsabbruch vor Antwortbeginn → genau zwei; Abbruch nach Antwortbeginn → genau einer. |

## 6. Abgrenzung Adapter / Port / Engine

| Aufgabe | Adapter | Port-Implementierung | Engine (Aufrufer) |
|---|---|---|---|
| Normalisierung, Offset-Map, Spracherkennung | – | – | ja |
| Überlänge prüfen | – | ja (vor Adapteraufruf) | setzt `max_input_chars` |
| Chunk-Plan, Coverage | – | ja | – |
| Prompt rendern, Begrenzer neutralisieren | – | ja | – |
| Runtime-Parameter setzen (Temperatur, Seed, Kontext, Thinking aus, Trunkierung aus, Cache aus) | ja, aus `inference_profile` | wählt das Profil aus dem Manifest | – |
| Transport, Deadline, Abbruch, 1 Wiederholung bei Transportfehler | ja | übergibt Deadline | setzt Deadline |
| Runtime-Fehler auf Fehlerklasse abbilden | ja (nur Störungsklassen) | – | – |
| Rohausgabe parsen und validieren (V01–V12) | nein: liefert nur Bytes und Umschlag | ja | – |
| Zitate auf Spans auflösen | nein | ja | – |
| Spans auf das Original abbilden | – | – | ja (Mappingfehler = Block) |
| Vertragsprüfung des Resultats (Port-Wächter) | – | – | ja, vor jeder Verwendung |
| Vereinigung mit Regeltreffern | – | – | ja |
| Entscheid BLOCK / REDACT / PSEUDONYMIZE / ALLOW | – | – | ja (Policy Engine) |
| Transformation, Egress-Recheck | – | – | ja |
| Queue, Schutzschalter, Concurrency je Tenant | – | – | ja (Gateway-Schicht) |
| Audit, Log, Kennzahl | nichts ausser technischer Zähler ohne Inhalt | nichts | ja, nur Allowlist |

Regeln:

1. Der Adapter parst, repariert, kürzt und filtert die Modellausgabe nicht. Er verwirft separaten Denktext ungelesen (Ausgabeschema Abschnitt 3). Einen Tool-Aufruf im Runtime-Umschlag meldet er als `finish_reason="unknown"` (INV-PC-05).
2. Der Adapter darf keine Inhaltsfehler erzeugen: Er wirft nur `ClassifierTimeout`, `-Unavailable`, `-Overloaded`, `-ResourceExhausted` oder `ModelPinMismatch`.
3. Der Adapter kennt weder Policy noch Kategorien noch Mandanten. Mandantenfairness gehört in die Queue der Engine (Architektur Abschnitt 12).
4. Der Port-Wächter validiert das Resultat erneut mit den Modellen aus Abschnitt 2 und prüft zusätzlich gegen den Aufruf: `coverage.text_len == len(text)`, Kategorien und Signale gegen den Kontext. Er misstraut damit auch der eigenen Port-Implementierung.

### 6.1 Plausibilitätsprüfung der Skizze

Die Skizze aus Abschnitt 2 wurde unverändert in eine Scratch-Datei ausserhalb des Repos kopiert und mit einem Prüfskript ausgeführt (kein Produktcode, kein Modellaufruf, kein Zugriff auf Ollama). Geprüft werden Strenge (`tenant_id`, Zeichenkette statt Enum, `1.0` statt Ganzzahl, leere Kategorienmenge), Wertebereiche (leerer Span, Score bei LLM, NER ohne `tokenizer`, Lücke in der Coverage, Span hinter Textende, unsortierte Kandidaten, LLM-Pin ohne Prompt-Version, ungültiger Digest, NER-Kandidat ohne NER-Pin, doppelter Pin je Quelle), `detail` nur aus der festen Liste (auch nicht `"DEMO PERSON"`) und Canary-Freiheit von `InferenceRequest`, `InferenceEnvelope` und Traceback. Befehl und Ergebnis nach der unabhängigen Prüfung: `python3 -I check.py` (Python 3.13.18, pydantic 2.13.5) → 22 Zeilen `PASS`, `checks=22 passed=22`, Exit-Code 0. Der Erstentwurf prüfte `detail` nur mit `str.isupper()`; das liess Freitext in Grossbuchstaben durch und wurde durch die geschlossene Liste `DETAIL_CODES` ersetzt. Das belegt nur die Typlogik, nicht das Verhalten einer Runtime. Erkenntnis: `raise … from None` unterdrückt die verkettete Ausnahme in der Traceback-Ausgabe, `__context__` bleibt aber am Objekt. Fehlerbehandlung und Logging dürfen daher nie `__context__` auswerten (Teil von INV-PC-10).

## 7. Vom separaten Spike zu liefern

Dieses Dokument enthält keine Messwerte.

| Nr. | Messgrösse | Bezug |
|---|---|---|
| M1 | Toleranz zwischen Deadline und tatsächlichem Abbruch je Runtime | INV-PC-13 |
| M2 | Meldet die Runtime den Modell-Digest je Antwort oder nur über eine Verwaltungsschnittstelle | Abschnitt 4 Regel 3 |
| M3 | Welche HTTP-Codes und Antwortformen liefern Ollama und `llama-server` bei Überlast, OOM und fehlendem Modell | Abschnitt 3 |
| M4 | Laufzeitkosten des Port-Wächters bei 4'096 Kandidaten | Abschnitt 6 Regel 4 |
| M5 | Wiederholstabilität des kanonischen Resultats bei 1 und 10 Slots | INV-PC-17, HYP-LAI-12 |

## Auswirkungen auf das Backlog

- PRIV-01 zerlegen: (a) Port-Typen und Port-Wächter mit INV-PC-01 bis -18 als Tests, (b) Ollama-Adapter für D1, (c) `llama-server`-Adapter nach Gate.
- CI-Regel «Kern importiert keinen Adapter» und Canary-Tests (T08, T19) als Merge-Gate.
- Freigabemanifest (Pins aus Abschnitt 4) als versionierte Datei; Regel «Pin geändert → neues `engine_release`» ins Release-Verfahren.

## Offene Punkte

| ID | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-PC-01 | Audit-Zuordnung unbrauchbarer Modellausgaben (Widerspruch Audit-Entwurf gegen Ausgabeschema) | (a) `blocked_input` / `uncertain_classification`, `detector_invalid_result` nur für Vertragsbruch; (b) alles unter `privacy_unavailable` / `detector_invalid_result` | (a): Status und HTTP-Code (403) passen zusammen; Entscheid mit Teilbereich Observability |
| OP-PC-02 | Antwort bei Überlänge des Klassifikationslimits | (a) 413 `PAYLOAD_TOO_LARGE` / `rejected` / `limit_exceeded`; (b) 403 `NOT_ANALYZABLE` | (a): Der Client kann kürzen; Festlegung im Fehlerkatalog |
| OP-PC-03 | ÄV-PC-01 (`request_id` nicht im Kontext), ÄV-PC-02 (7 Kategorien statt feiner Typen), ÄV-PC-03 (zusätzliche Fehlerklassen) | annehmen oder Architekturskizze beibehalten | annehmen; Architektur Abschnitt 14 beim nächsten Stand nachführen |
| OP-PC-04 | Pins im Audit | (a) nur über `engine_release`; (b) eigenes Feld `classifier_manifest` | (a), solange das Manifest versioniert im Repo liegt; `ausgabeschema-und-validierung.md` Abschnitt 7 führt die Provenienz unter «Audit» und ist anzugleichen |
| OP-PC-05 | Ort der Adapter | (a) Unterpaket in `packages/privacy` mit Importverbot; (b) in `apps/gateway` | (a) für D1; (b) prüfen, wenn weitere Runtimes dazukommen |
