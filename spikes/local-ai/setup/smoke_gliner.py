"""Smoke test for the GLiNER PII alternative (throwaway validation code).

Loads a multilingual GLiNER PII model on CPU and runs one synthetic German
sentence. Only synthetic data. Set HF_HOME before running; set HF_HUB_OFFLINE=1
to prove that no download is needed once the model is cached.

Usage: HF_HOME=/opt/spike-venv/hf-cache /opt/spike-venv/bin/python smoke_gliner.py
"""

from __future__ import annotations

import json
import resource
import time

MODEL_ID = "urchade/gliner_multi_pii-v1"
MODEL_REVISION = "1fcf13e85f4eef5394e1fcd406cf2ca9ea82351d"

TEXT = (
    "Frau Jana Beispiel (jana.beispiel@example.test, Tel. +41 00 123 45 67) wohnt an der "
    "Musterstrasse 12, 8000 Zürich. Bitte die Rückzahlung auf IBAN CH93 0076 2011 6238 5295 7 "
    "überweisen."
)
LABELS = ["person", "email", "phone number", "address", "iban"]


def main() -> int:
    t0 = time.perf_counter()
    import torch
    from gliner import GLiNER

    t1 = time.perf_counter()
    model = GLiNER.from_pretrained(MODEL_ID, revision=MODEL_REVISION)
    model.eval()
    t2 = time.perf_counter()
    entities = model.predict_entities(TEXT, LABELS, threshold=0.5)
    t3 = time.perf_counter()
    timings = []
    for _ in range(5):
        s = time.perf_counter()
        model.predict_entities(TEXT, LABELS, threshold=0.5)
        timings.append(time.perf_counter() - s)
    report = {
        "model": MODEL_ID,
        "revision": MODEL_REVISION,
        "torch": torch.__version__,
        "torch_threads": torch.get_num_threads(),
        "import_s": round(t1 - t0, 2),
        "load_s": round(t2 - t1, 2),
        "first_predict_s": round(t3 - t2, 3),
        "warm_predict_s_min_max": [round(min(timings), 3), round(max(timings), 3)],
        "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024),
        "text_chars": len(TEXT),
        "entities": [
            {
                "label": e["label"],
                "start": e["start"],
                "end": e["end"],
                "value": e["text"],
                "score": round(float(e["score"]), 3),
                "offsets_match": TEXT[e["start"] : e["end"]] == e["text"],
            }
            for e in entities
        ],
    }
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
