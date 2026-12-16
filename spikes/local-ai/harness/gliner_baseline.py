"""GLiNER baseline behind the detector port (throwaway validation code).

Only usable when `gliner` is importable (venv /opt/spike-venv); otherwise
`is_available()` returns False and callers skip the detector cleanly.
The model is loaded from the local Hugging Face cache in offline mode; nothing
is downloaded at run time. GLiNER has no notion of document-level risk flags.
"""

from __future__ import annotations

import importlib.util
import os
import re
import time
from typing import Any

MODEL_ID = "urchade/gliner_multi_pii-v1"
MODEL_REVISION = "1fcf13e85f4eef5394e1fcd406cf2ca9ea82351d"
DEFAULT_HF_HOME = "/opt/spike-venv/hf-cache"
DEFAULT_THRESHOLD = 0.5

# Natural-language labels per entity type (several labels may map to one type).
LABELS_BY_TYPE: dict[str, tuple[str, ...]] = {
    "PERSON": ("person",),
    "EMAIL": ("email",),
    "PHONE": ("phone number",),
    "ADDRESS": ("address",),
    "IBAN": ("iban",),
    "CH_AHV": ("social security number",),
    "CARD": ("credit card number",),
    "SECRET": ("password", "api key"),
}

# The model config limits one pass to 384 word tokens; stay well below it.
CHUNK_WORDS = 150
CHUNK_OVERLAP_WORDS = 30
_WORD_RE = re.compile(r"\S+")


def is_available() -> bool:
    return importlib.util.find_spec("gliner") is not None


def chunk_spans(text: str, chunk_words: int = CHUNK_WORDS,
                overlap_words: int = CHUNK_OVERLAP_WORDS) -> list[tuple[int, int]]:
    """Character windows of at most `chunk_words` whitespace words, overlapping."""
    words = [(m.start(), m.end()) for m in _WORD_RE.finditer(text)]
    if not words:
        return []
    if len(words) <= chunk_words:
        return [(0, len(text))]
    spans = []
    step = chunk_words - overlap_words
    for first in range(0, len(words), step):
        last = min(first + chunk_words, len(words)) - 1
        spans.append((words[first][0], words[last][1]))
        if last == len(words) - 1:
            break
    return spans


class GlinerDetector:
    def __init__(self, threshold: float = DEFAULT_THRESHOLD, model_id: str = MODEL_ID,
                 revision: str = MODEL_REVISION,
                 labels_by_type: dict[str, tuple[str, ...]] | None = None) -> None:
        if not is_available():
            raise RuntimeError("gliner is not importable in this interpreter")
        os.environ.setdefault("HF_HOME", DEFAULT_HF_HOME)
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
        from gliner import GLiNER  # imported lazily: heavy, optional dependency

        started = time.perf_counter()
        self.model = GLiNER.from_pretrained(model_id, revision=revision)
        self.model.eval()
        self.load_s = round(time.perf_counter() - started, 3)
        self.threshold = threshold
        self.model_id = model_id
        self.revision = revision
        self.labels_by_type = {t: tuple(v) for t, v in (labels_by_type or LABELS_BY_TYPE).items()}
        self.type_by_label = {label: t for t, labels in self.labels_by_type.items()
                              for label in labels}
        self.labels = list(self.type_by_label)

    def info(self) -> dict[str, Any]:
        import gliner
        import torch

        return {
            "model": self.model_id, "revision": self.revision, "threshold": self.threshold,
            "labels_by_type": {t: list(v) for t, v in self.labels_by_type.items()},
            "gliner_version": getattr(gliner, "__version__", None),
            "torch_version": torch.__version__, "torch_threads": torch.get_num_threads(),
            "load_s": self.load_s, "chunk_words": CHUNK_WORDS,
            "chunk_overlap_words": CHUNK_OVERLAP_WORDS,
        }

    def detect(self, text: str) -> dict[str, Any]:
        """Return a benchmark record fragment (entities with code point offsets)."""
        started = time.perf_counter()
        found: dict[tuple[str, int, int], float] = {}
        mismatches = 0
        for c_start, c_end in chunk_spans(text):
            chunk = text[c_start:c_end]
            for ent in self.model.predict_entities(chunk, self.labels, threshold=self.threshold):
                etype = self.type_by_label.get(ent["label"])
                if etype is None:
                    continue
                start, end = c_start + int(ent["start"]), c_start + int(ent["end"])
                if not (0 <= start < end <= len(text)) or text[start:end] != ent["text"]:
                    mismatches += 1  # offset disagreement: never trust such a span
                    continue
                key = (etype, start, end)
                found[key] = max(found.get(key, 0.0), float(ent["score"]))
        entities = [
            {"type": t, "start": s, "end": e, "value": text[s:e], "score": round(score, 4)}
            for (t, s, e), score in sorted(found.items(), key=lambda kv: (kv[0][1], kv[0][2]))
        ]
        error = None
        if mismatches:
            error = {"code": "SLICE_MISMATCH", "detail": f"{mismatches} spans with offset mismatch"}
        return {
            "status": "complete",
            "error": error,
            "schema_valid": None,
            "risk_flags": None,
            "entities": entities,
            "timing": {"wall_s": round(time.perf_counter() - started, 4)},
            "extra": {"n_chunks": len(chunk_spans(text))},
        }
