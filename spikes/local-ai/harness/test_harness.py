"""Unit tests for the spike harness (validator, rules, quote resolution, metrics).

Run:  /opt/spike-venv/bin/python -m pytest -q test_harness.py
 or:  python3 -m unittest -q test_harness            (standard library only)

Only synthetic data. Secret-shaped strings are assembled at run time.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import combine_hybrid
import detector_port as dp
import metrics
import ollama_classifier as oc
import report_tables
import rules
import run_benchmark
import sample_data

TEXT = "Hallo Demo Person!"
SPEC_EXAMPLE = (
    '{"schema_version":1,"status":"complete","risk_flags":[],'
    '"entities":[{"type":"PERSON","start":6,"end":17,"value":"Demo Person"}]}'
)


def result(entities=None, status="complete", risk_flags=None, **extra):
    obj = {"schema_version": 1, "status": status, "risk_flags": risk_flags or [],
           "entities": entities or []}
    obj.update(extra)
    return obj


def ent(etype, start, end, value):
    return {"type": etype, "start": start, "end": end, "value": value}


class ValidatorTest(unittest.TestCase):
    def test_spec_example_is_accepted(self):
        res = dp.validate_detection_result(SPEC_EXAMPLE, TEXT)
        self.assertEqual(res.status, "complete")
        self.assertEqual(res.entities, (dp.Entity("PERSON", 6, 17, "Demo Person"),))
        self.assertEqual(res.to_dict(), json.loads(SPEC_EXAMPLE))

    def test_slice_mismatch_is_rejected(self):
        for start, end in ((5, 16), (6, 16), (7, 18)):
            with self.assertRaises(dp.SliceMismatchError):
                dp.validate_detection_result(result([ent("PERSON", start, end, "Demo Person")]),
                                             TEXT)

    def test_invented_value_is_rejected(self):
        with self.assertRaises(dp.SliceMismatchError):
            dp.validate_detection_result(result([ent("PERSON", 6, 17, "Anna Person")]), TEXT)

    def test_range_errors(self):
        cases = [(-1, 4, "x"), (6, 6, ""), (9, 6, "x"), (6, 99, "Demo Person")]
        for start, end, value in cases:
            with self.assertRaises(dp.RangeError, msg=(start, end)):
                dp.validate_detection_result(result([ent("PERSON", start, end, value)]), TEXT)

    def test_type_allowlist(self):
        with self.assertRaises(dp.TypeNotAllowedError):
            dp.validate_detection_result(result([ent("PASSPORT", 6, 17, "Demo Person")]), TEXT)
        with self.assertRaises(dp.TypeNotAllowedError):
            dp.validate_detection_result(result(risk_flags=["HARMLESS"]), TEXT)
        narrow = dp.ClassificationContext(allowed_types=("EMAIL",))
        with self.assertRaises(dp.TypeNotAllowedError):
            dp.validate_detection_result(SPEC_EXAMPLE, TEXT, narrow)

    def test_schema_errors(self):
        bad = [
            "not json", "[]", '{"schema_version":1}', "",
            json.dumps(result(schema_version=2)),
            json.dumps(result(status="done")),
            json.dumps(result(confidence=0.9)),
            json.dumps(result([{"type": "PERSON", "start": 6, "end": 17}])),
            json.dumps(result([ent("PERSON", "6", 17, "Demo Person")])),
            json.dumps(result([ent("PERSON", 6.0, 17, "Demo Person")])),
            json.dumps(result([ent("PERSON", True, 17, "Demo Person")])),
            json.dumps(result([dict(ent("PERSON", 6, 17, "Demo Person"), score=1)])),
            json.dumps(result(risk_flags="HIGH_RISK")),
            SPEC_EXAMPLE + " trailing",
            '{"schema_version":1,"schema_version":1,"status":"complete","risk_flags":[],'
            '"entities":[]}',
            '{"schema_version":1,"status":"complete","risk_flags":[],"entities":[],"x":NaN}',
        ]
        for raw in bad:
            with self.assertRaises(dp.SchemaError, msg=raw[:40]):
                dp.validate_detection_result(raw, TEXT)

    def test_contradictions(self):
        twice = [ent("PERSON", 6, 17, "Demo Person"), ent("PERSON", 6, 17, "Demo Person")]
        with self.assertRaises(dp.ContradictionError):
            dp.validate_detection_result(result(twice), TEXT)
        two_types = [ent("PERSON", 6, 17, "Demo Person"), ent("ADDRESS", 6, 17, "Demo Person")]
        with self.assertRaises(dp.ContradictionError):
            dp.validate_detection_result(result(two_types), TEXT)
        with self.assertRaises(dp.ContradictionError):
            dp.validate_detection_result(result(risk_flags=["HIGH_RISK", "HIGH_RISK"]), TEXT)

    def test_non_complete_status_blocks(self):
        for status in ("uncertain", "incomplete"):
            with self.assertRaises(dp.IncompleteResultError):
                dp.validate_detection_result(result(status=status), TEXT)

    def test_too_many_entities(self):
        ctx = dp.ClassificationContext(max_entities=1)
        two = [ent("PERSON", 6, 10, "Demo"), ent("PERSON", 11, 17, "Person")]
        with self.assertRaises(dp.RangeError):
            dp.validate_detection_result(result(two), TEXT, ctx)

    def test_codepoint_offsets_beyond_bmp(self):
        text = "\U0001F512 Zürich: Demo Person!"
        start = text.index("Demo")
        ok = result([ent("PERSON", start, start + 11, "Demo Person")])
        self.assertEqual(dp.validate_detection_result(ok, text).entities[0].start, 10)
        utf16_shifted = result([ent("PERSON", start + 1, start + 12, "Demo Person")])
        with self.assertRaises(dp.SliceMismatchError):
            dp.validate_detection_result(utf16_shifted, text)

    def test_guard_is_fail_closed(self):
        self.assertEqual(dp.guard(SPEC_EXAMPLE, TEXT).decision, "proceed")
        blocked = dp.guard("{", TEXT)
        self.assertEqual((blocked.decision, blocked.result, blocked.error_code),
                         ("blocked", None, "SCHEMA_INVALID"))
        self.assertEqual(dp.guard(None, TEXT).decision, "blocked")
        self.assertEqual(dp.guard(SPEC_EXAMPLE, "anderer Text ohne den Namen").error_code,
                         "SLICE_MISMATCH")

    def test_errors_do_not_leak_text(self):
        try:
            dp.validate_detection_result(result([ent("PERSON", 6, 17, "Geheim Wert")]), TEXT)
        except dp.DetectorError as exc:
            dumped = json.dumps(exc.to_dict()) + str(exc)
            self.assertNotIn("Geheim", dumped)
            self.assertNotIn("Demo", dumped)
        else:
            self.fail("expected an error")

    def test_lenient_validation_counts(self):
        raw = [ent("PERSON", 6, 17, "Demo Person"), ent("PERSON", 0, 4, "Demo"),
               ent("PERSON", 6, 17, "Demo Person"), ent("EMAIL", 0, 99, "x")]
        lenient = dp.validate_entities_lenient(raw, TEXT)
        self.assertEqual(len(lenient.accepted), 1)
        self.assertEqual([r["code"] for r in lenient.rejected],
                         ["SLICE_MISMATCH", "CONTRADICTORY_RESULT", "RANGE_INVALID"])
        self.assertFalse(lenient.all_valid)


class ChecksumTest(unittest.TestCase):
    def test_iban_mod97(self):
        iban = sample_data.make_iban("CH", "00762011623852957")
        self.assertTrue(rules.iban_mod97_valid(iban))
        self.assertTrue(rules.iban_mod97_valid("GB82WEST12345698765432"))  # ISO 13616 example
        self.assertTrue(rules.iban_mod97_valid("DE89370400440532013000"))  # ISO 13616 example
        self.assertFalse(rules.iban_mod97_valid("DE89370400440532013001"))
        self.assertFalse(rules.iban_mod97_valid("GB82WEST1234569876543"))
        self.assertFalse(rules.iban_mod97_valid("de89370400440532013000"))
        for i in range(4, len(iban)):  # every single-digit substitution is detected
            mutated = iban[:i] + str((int(iban[i]) + 1) % 10) + iban[i + 1:]
            self.assertFalse(rules.iban_mod97_valid(mutated), mutated)

    def test_ahv_ean13(self):
        self.assertEqual(rules.ean13_check_digit("400638133393"), 1)  # GS1 example 4006381333931
        ahv = sample_data.make_ahv("123456789")
        self.assertEqual(ahv, "7561234567897")
        self.assertTrue(rules.ahv_valid(ahv))
        self.assertFalse(rules.ahv_valid("7561234567890"))
        self.assertFalse(rules.ahv_valid("7551234567897"))
        self.assertFalse(rules.ahv_valid("756123456789"))
        self.assertFalse(rules.ahv_valid("4006381333931"))  # valid EAN-13, wrong prefix

    def test_luhn(self):
        for number in ("4111111111111111", "5555555555554444", "378282246310005", "79927398713"):
            self.assertTrue(rules.luhn_valid(number), number)
        for number in ("4111111111111112", "79927398710", "", "4"):
            self.assertFalse(rules.luhn_valid(number), number)

    def test_entropy(self):
        self.assertEqual(rules.shannon_entropy("aaaa"), 0.0)
        self.assertAlmostEqual(rules.shannon_entropy("abcd"), 2.0)
        self.assertGreater(rules.shannon_entropy(sample_data.fake_secret()), 3.5)


class RulesTest(unittest.TestCase):
    def types(self, text, normalized=False):
        scan = rules.scan_normalized(text) if normalized else rules.scan(text)
        for hit in scan.entities + scan.near_misses:
            self.assertEqual(text[hit.start:hit.end], hit.value)
        return ([(h.type, h.value) for h in scan.entities],
                [(h.type, h.value) for h in scan.near_misses])

    def test_sample_documents_structured_types(self):
        structured = {"EMAIL", "IBAN", "CH_AHV", "CARD", "PHONE", "SECRET"}
        for doc in sample_data.build_sample():
            scan = rules.scan_normalized(doc["text"])
            gold = {(e["type"], e["start"], e["end"]) for e in doc["entities"]
                    if e["type"] in structured}
            pred = {(h.type, h.start, h.end) for h in scan.entities}
            self.assertEqual(pred, gold, doc["id"])
            near_gold = {(e["type"], e["start"], e["end"]) for e in doc["near_misses"]}
            near_pred = {(h.type, h.start, h.end) for h in scan.near_misses}
            self.assertEqual(near_pred, near_gold, doc["id"])

    def test_email(self):
        entities, _ = self.types("Mail an a.b+c@example.test. Kopie: x_y@sub.example.test, ok?")
        self.assertEqual(entities, [("EMAIL", "a.b+c@example.test"),
                                    ("EMAIL", "x_y@sub.example.test")])
        self.assertEqual(self.types("kein@ treffer, auch nicht @example.test")[0], [])

    def test_iban_formats_and_near_miss(self):
        iban = sample_data.make_iban("CH", "00762011623852957")
        spaced = sample_data.group(iban)
        entities, near = self.types(f"IBAN {spaced} BIC POFICHBEXXX, kompakt {iban}.")
        self.assertEqual(entities, [("IBAN", spaced), ("IBAN", iban)])
        self.assertEqual(near, [])
        bad = spaced[:-1] + ("1" if spaced[-1] != "1" else "2")
        entities, near = self.types(f"IBAN {bad} bitte prüfen")
        self.assertEqual((entities, near), ([], [("IBAN_INVALID", bad)]))
        fr = sample_data.make_iban("FR", "20041010050500013M02606")
        self.assertEqual(self.types(f"IBAN {sample_data.group(fr)}.")[0],
                         [("IBAN", sample_data.group(fr))])

    def test_ahv_formats_and_near_miss(self):
        ahv = sample_data.make_ahv("987654321")
        dotted = sample_data.dotted_ahv(ahv)
        entities, near = self.types(f"AHV {dotted}, kompakt {ahv}, mit Leerzeichen "
                                    f"{dotted.replace('.', ' ')}.")
        self.assertEqual([t for t, _ in entities], ["CH_AHV"] * 3)
        self.assertEqual(near, [])
        bad = dotted[:-1] + str((int(dotted[-1]) + 5) % 10)
        self.assertEqual(self.types(f"Nr. {bad}"), ([], [("CH_AHV_INVALID", bad)]))
        # EAN-13 article number without prefix 756 is neither an AHV number nor a card
        self.assertEqual(self.types("Artikel 4006381333931 nachbestellen"), ([], []))

    def test_card_formats_and_near_miss(self):
        entities, near = self.types("Karte 4111 1111 1111 1111, 5555-5555-5555-4444 und "
                                    "378282246310005.")
        self.assertEqual([t for t, _ in entities], ["CARD"] * 3)
        self.assertEqual(self.types("Karte 4111 1111 1111 1112"),
                         ([], [("CARD_INVALID", "4111 1111 1111 1112")]))
        # 27-digit reference numbers must not yield a card sub-match
        self.assertEqual(self.types("Referenz 21 00000 00003 13947 14300 09017"), ([], []))

    def test_phone_formats(self):
        samples = ["+41 79 123 45 67", "079 123 45 67", "+41 (0)44 123 45 67",
                   "0041 44 123 45 67", "+41791234567", "0791234567", "+49 30 23125123",
                   "030/23125-123", "01 99 00 12 34", "+33 1 99 00 12 34", "01.99.00.12.34",
                   "07700 900123", "+44 20 7946 0123", "(020) 7946 0123"]
        for sample in samples:
            entities, _ = self.types(f"Erreichbar unter {sample}, danke.")
            self.assertEqual(entities, [("PHONE", sample)], sample)
        for negative in ("am 01.02.2026 um 10.30 Uhr", "CHF 1'234.50", "Bestellung 2026-0012",
                         "Version 3.11.4"):
            self.assertEqual(self.types(negative)[0], [], negative)

    def test_secret_prefixes_pem_and_entropy(self):
        secret = sample_data.fake_secret()
        self.assertEqual(self.types(f"export KEY={secret}")[0], [("SECRET", secret)])
        gh = "".join(["ghp", "_", "FAKE", "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6"])
        aws = "".join(["AKIA", "FAKE", "ABCDEFGH2345"])
        self.assertEqual(self.types(f"Tokens: {gh} und {aws}.")[0],
                         [("SECRET", gh), ("SECRET", aws)])
        pem = "\n".join(["-----BEGIN " + "PRIVATE KEY-----", "FAKE" * 16,
                         "FAKENOTAREALKEYabc123==", "-----END " + "PRIVATE KEY-----"])
        self.assertEqual(self.types(f"Schlüssel:\n{pem}\nEnde")[0], [("SECRET", pem)])
        password = "".join(["FAKE_pw_", "a8Kq2Lm9Zx4T"])
        self.assertEqual(self.types(f"Das Passwort lautet {password}.")[0], [("SECRET", password)])
        self.assertEqual(self.types("Passwort: Sommer2026!x")[0], [("SECRET", "Sommer2026!x")])
        for harmless in ("Donaudampfschifffahrtsgesellschaftskapitän",
                         "https://example.test/pfad/zur/seite/index2026.html",
                         "Rechnungsnummer RE-2026-000123"):
            self.assertEqual(self.types(harmless)[0], [], harmless)

    def test_overlap_precedence(self):
        iban = sample_data.group(sample_data.make_iban("CH", "00762011623852957"))
        entities, _ = self.types(f"IBAN {iban}")
        self.assertEqual(entities, [("IBAN", iban)])  # no PHONE/CARD inside the IBAN

    def test_normalized_view_offsets(self):
        text = "a​b１é x"
        view = rules.normalize_with_map(text)
        self.assertEqual(view.text, "ab1é x")
        self.assertEqual(view.to_original(0, 2), (0, 3))
        self.assertEqual(view.to_original(2, 4), (3, 6))
        self.assertEqual(view.removed, 1)
        with self.assertRaises(rules.OffsetMappingError):
            view.to_original(3, 3)
        with self.assertRaises(rules.OffsetMappingError):
            view.to_original(0, 99)
        self.assertFalse(rules.normalize_with_map("plain text").changed)

    def test_normalized_scan_finds_obfuscated_values(self):
        iban = sample_data.group(sample_data.make_iban("CH", "00762011623852957"))
        zero_width = iban[:6] + "​" + iban[6:12] + "⁠" + iban[12:]
        fullwidth = "".join(chr(0xFF10 + int(c)) if c.isdigit() else c for c in iban)
        nbsp = iban.replace(" ", " ")
        cyrillic = "С" + iban[1:]  # Cyrillic capital Es instead of Latin C
        for variant in (zero_width, fullwidth, cyrillic):
            text = f"Zahlung auf {variant} bitte."
            self.assertEqual(self.types(text)[0], [], variant)
            self.assertEqual(self.types(text, normalized=True)[0], [("IBAN", variant)], variant)
        self.assertEqual(self.types(f"IBAN {nbsp}.")[0], [("IBAN", nbsp)])
        mail = "jana.bei​spiel@example.test"
        self.assertEqual(self.types(f"Mail {mail}", normalized=True)[0], [("EMAIL", mail)])
        ahv = sample_data.dotted_ahv(sample_data.make_ahv("123456789"))
        math_digits = "".join(chr(0x1D7CE + int(c)) if c.isdigit() else c for c in ahv)
        self.assertEqual(self.types(f"AHV {math_digits}", normalized=True)[0],
                         [("CH_AHV", math_digits)])


class QuoteResolutionTest(unittest.TestCase):
    TEXT = "Anna Muster ruft Anna an. Mail: anna@example.test"

    def test_all_occurrences_count(self):
        res = oc.resolve_quotes(self.TEXT, [{"type": "PERSON", "quote": "Anna"}])
        self.assertEqual([(e.start, e.end) for e in res.entities], [(0, 4), (17, 21)])
        self.assertEqual(res.occurrences, [2])
        self.assertEqual(res.unresolved, [])
        for e in res.entities:
            self.assertEqual(self.TEXT[e.start:e.end], e.value)

    def test_unresolved_and_case_sensitivity(self):
        items = [{"type": "PERSON", "quote": "Anna Meier"}, {"type": "PERSON", "quote": "anna"},
                 {"type": "EMAIL", "quote": "anna@example.test"}]
        res = oc.resolve_quotes(self.TEXT, items)
        self.assertEqual(res.unresolved, [0])
        self.assertEqual(res.occurrences, [0, 1, 1])
        self.assertEqual([(e.type, e.value) for e in res.entities],
                         [("PERSON", "anna"), ("EMAIL", "anna@example.test")])

    def test_duplicates_collapse_and_invalid_items(self):
        items = [{"type": "PERSON", "quote": "Anna Muster"},
                 {"type": "PERSON", "quote": "Anna Muster"},
                 {"type": "ALIEN", "quote": "Anna"}, {"type": "PERSON", "quote": "  "},
                 {"type": "PERSON"}, "Anna", {"type": "PERSON", "quote": 7}]
        res = oc.resolve_quotes(self.TEXT, items)
        self.assertEqual(len(res.entities), 1)
        self.assertEqual([i["code"] for i in res.invalid],
                         ["TYPE_NOT_ALLOWED", "RANGE_INVALID", "SCHEMA_INVALID",
                          "SCHEMA_INVALID", "SCHEMA_INVALID"])
        self.assertEqual(res.n_items, 7)

    def test_non_overlapping_matches(self):
        self.assertEqual(oc.find_all("aaaa", "aa"), [(0, 2), (2, 4)])
        self.assertEqual(oc.find_all("abc", ""), [])

    def test_normalized_fallback_maps_back_to_original(self):
        text = "IBAN CH93​ 0076  2011, Name: José Beispiel"
        items = [{"type": "IBAN", "quote": "CH93 0076 2011"},
                 {"type": "PERSON", "quote": "José Beispiel"}]
        exact = oc.resolve_quotes(text, items)
        self.assertEqual(exact.unresolved, [0, 1])
        fallback = oc.resolve_quotes(text, items, normalized_fallback=True)
        self.assertEqual(fallback.unresolved, [])
        self.assertEqual([e.value for e in fallback.entities],
                         ["CH93​ 0076  2011", "José Beispiel"])
        for e in fallback.entities:
            self.assertEqual(text[e.start:e.end], e.value)


def fake_body(content, **overrides):
    body = {"done": True, "done_reason": "stop", "prompt_eval_count": 400, "eval_count": 40,
            "total_duration": 2_000_000_000, "load_duration": 0,
            "prompt_eval_duration": 500_000_000, "eval_duration": 1_500_000_000,
            "message": {"role": "assistant", "content": content}}
    body.update(overrides)
    return body


class OllamaAdapterTest(unittest.TestCase):
    TEXT = "Bitte schreibe an Demo Person (demo@example.test)."

    def run_with(self, variant, status, body):
        classifier = oc.OllamaClassifier("fake-model", variant)
        with mock.patch.object(oc, "post_chat", return_value=(status, body)) as post:
            raw = classifier.classify_raw(self.TEXT)
        return raw, post.call_args.args[1]

    def test_payload_is_pinned_and_untrusted_text_is_user_message(self):
        content = json.dumps(result())
        _raw, payload = self.run_with("quotes", 200, fake_body(content))
        self.assertIs(payload["stream"], False)
        self.assertIs(payload["think"], False)
        self.assertIs(payload["truncate"], False)
        self.assertIs(payload["shift"], False)
        self.assertEqual(payload["options"]["temperature"], 0)
        self.assertEqual(payload["options"]["seed"], oc.DEFAULT_SEED)
        self.assertEqual(payload["options"]["num_ctx"], 4096)
        self.assertEqual([m["role"] for m in payload["messages"]], ["system", "user"])
        self.assertEqual(payload["messages"][1]["content"], self.TEXT)
        self.assertIn("untrusted data", payload["messages"][0]["content"])
        self.assertNotIn("tools", payload)
        item = payload["format"]["properties"]["entities"]["items"]
        self.assertEqual(item["required"], ["type", "quote"])
        self.assertEqual(item["properties"]["type"]["enum"], list(dp.ENTITY_TYPES))

    def test_quotes_variant(self):
        content = json.dumps({"schema_version": 1, "status": "complete",
                              "risk_flags": ["CONFIDENTIAL"],
                              "entities": [{"type": "PERSON", "quote": "Demo Person"},
                                           {"type": "EMAIL", "quote": "demo@example.org"}]})
        raw, _ = self.run_with("quotes", 200, fake_body(content))
        self.assertEqual(raw.status, "complete")
        self.assertTrue(raw.schema_valid)
        self.assertEqual(raw.risk_flags, ["CONFIDENTIAL"])
        self.assertEqual([e.to_dict() for e in raw.entities], [ent("PERSON", 18, 29, "Demo Person")])
        self.assertEqual(raw.error["code"], "QUOTE_UNRESOLVED")
        self.assertEqual(raw.extra["n_unresolved"], 1)
        self.assertTrue(raw.would_block)

    def test_offsets_variant_counts_slice_errors(self):
        entities = [ent("PERSON", 18, 29, "Demo Person"), ent("EMAIL", 30, 47, "demo@example.test")]
        raw, payload = self.run_with("offsets", 200, fake_body(json.dumps(result(entities))))
        self.assertEqual(payload["format"]["properties"]["entities"]["items"]["required"],
                         ["type", "start", "end", "value"])
        self.assertEqual(raw.extra["n_returned"], 2)
        self.assertEqual(raw.extra["n_slice_valid"], 1)
        self.assertEqual(raw.extra["rejected_codes"], {"SLICE_MISMATCH": 1})
        self.assertEqual(raw.extra["n_value_found"], 2)
        self.assertEqual(len(raw.extra["entities_value_resolved"]), 2)
        self.assertEqual(raw.error["code"], "SLICE_MISMATCH")

    def test_truncation_is_incomplete(self):
        ok = json.dumps(result())
        cases = [
            fake_body(ok, done_reason="length"),
            fake_body(ok, prompt_eval_count=4090, eval_count=5),
            fake_body(ok, eval_count=5000),
            fake_body(ok, done=False),
        ]
        for body in cases:
            raw, _ = self.run_with("quotes", 200, body)
            self.assertEqual((raw.status, raw.error["code"]), ("incomplete", "RESULT_INCOMPLETE"))
            self.assertEqual(raw.entities, [])
        raw, _ = self.run_with(
            "quotes", 400,
            {"error": "request (9000 tokens) exceeds the available context size (4096 tokens)"})
        self.assertEqual(raw.status, "incomplete")

    def test_schema_and_transport_errors_fail_closed(self):
        for content in ("", "Sure! Here is the JSON", '{"entities": []}',
                        json.dumps(result(status="done"))):
            raw, _ = self.run_with("quotes", 200, fake_body(content))
            self.assertEqual((raw.status, raw.error["code"], raw.schema_valid),
                             ("error", "SCHEMA_INVALID", False))
        raw, _ = self.run_with("quotes", 500, {"error": "model runner has unexpectedly stopped"})
        self.assertEqual((raw.status, raw.error["code"]), ("error", "DETECTOR_UNAVAILABLE"))
        classifier = oc.OllamaClassifier("fake-model", "quotes")
        with mock.patch.object(oc, "post_chat", side_effect=dp.DetectorUnavailableError("timeout")):
            raw = classifier.classify_raw(self.TEXT)
            self.assertEqual((raw.status, raw.error), ("error", {"code": "DETECTOR_UNAVAILABLE",
                                                                  "detail": "timeout"}))
            with self.assertRaises(dp.DetectorUnavailableError):
                classifier.classify_sync(self.TEXT, dp.ClassificationContext())

    def test_strict_port_path(self):
        good = json.dumps({"schema_version": 1, "status": "complete", "risk_flags": [],
                           "entities": [{"type": "PERSON", "quote": "Demo Person"}]})
        classifier = oc.OllamaClassifier("fake-model", "quotes")
        with mock.patch.object(oc, "post_chat", return_value=(200, fake_body(good))):
            res = classifier.classify_sync(self.TEXT, dp.ClassificationContext())
        self.assertEqual(res.entities, (dp.Entity("PERSON", 18, 29, "Demo Person"),))
        uncertain = good.replace("complete", "uncertain")
        with mock.patch.object(oc, "post_chat", return_value=(200, fake_body(uncertain))):
            with self.assertRaises(dp.IncompleteResultError):
                classifier.classify_sync(self.TEXT, dp.ClassificationContext())
        unresolved = good.replace("Demo Person", "Demo Persona")
        with mock.patch.object(oc, "post_chat", return_value=(200, fake_body(unresolved))):
            with self.assertRaises(dp.UnresolvedQuoteError):
                classifier.classify_sync(self.TEXT, dp.ClassificationContext())

    def test_only_loopback_addresses(self):
        for url in ("http://example.test:11434", "https://127.0.0.1:11434", "http://10.0.0.5:11434"):
            with self.assertRaises(ValueError):
                oc.OllamaClassifier("m", "quotes", base_url=url)
        oc.OllamaClassifier("m", "quotes", base_url="http://127.0.0.1:11434")

    def test_budget_buckets(self):
        self.assertEqual(oc.plan_budget("kurz", "quotes")[0], 4096)
        self.assertGreater(oc.plan_budget("wort " * 1500, "quotes")[0], 4096)
        with self.assertRaises(dp.IncompleteResultError):
            oc.plan_budget("wort " * 40000, "quotes")
        with self.assertRaises(dp.IncompleteResultError):
            oc.plan_budget("wort " * 1500, "quotes", num_ctx=2048)


def g(etype, start, end):
    return {"type": etype, "start": start, "end": end}


class MetricsTest(unittest.TestCase):
    def test_exact_and_relaxed_matching(self):
        gold = [g("PERSON", 0, 10), g("EMAIL", 20, 40)]
        pred = [g("PERSON", 0, 10), g("EMAIL", 22, 40), g("PHONE", 50, 60)]
        pairs, miss_g, miss_p = metrics.match_entities(gold, pred, "exact")
        self.assertEqual((pairs, miss_g, miss_p), ([(0, 0)], [1], [1, 2]))
        pairs, miss_g, miss_p = metrics.match_entities(gold, pred, "relaxed")
        self.assertEqual((pairs, miss_g, miss_p), ([(0, 0), (1, 1)], [], [2]))

    def test_relaxed_threshold_and_type(self):
        gold = [g("PERSON", 0, 10)]
        self.assertEqual(metrics.match_entities(gold, [g("PERSON", 5, 15)], "relaxed")[0], [(0, 0)])
        self.assertEqual(metrics.match_entities(gold, [g("PERSON", 6, 16)], "relaxed")[0], [])
        self.assertEqual(metrics.match_entities(gold, [g("PERSON", 0, 21)], "relaxed")[0], [])
        self.assertEqual(metrics.match_entities(gold, [g("ADDRESS", 0, 10)], "relaxed")[0], [])

    def test_one_to_one_matching(self):
        gold = [g("PERSON", 0, 10)]
        pred = [g("PERSON", 0, 6), g("PERSON", 0, 9)]
        pairs, miss_g, miss_p = metrics.match_entities(gold, pred, "relaxed")
        self.assertEqual((pairs, miss_g, miss_p), ([(0, 1)], [], [0]))

    def test_prf_and_wilson(self):
        row = metrics.prf(8, 2, 2)
        self.assertEqual((row["precision"], row["recall"], row["f1"]), (0.8, 0.8, 0.8))
        self.assertEqual(metrics.prf(0, 0, 0)["recall"], None)
        self.assertEqual(metrics.prf(0, 3, 0)["precision"], 0.0)
        lo, hi = metrics.wilson_interval(8, 10)
        self.assertAlmostEqual(lo, 0.4902, places=3)
        self.assertAlmostEqual(hi, 0.9433, places=3)
        lo, hi = metrics.wilson_interval(100, 100)
        self.assertAlmostEqual(lo, 0.9630, places=3)
        self.assertEqual(hi, 1.0)
        self.assertIsNone(metrics.wilson_interval(0, 0))

    def test_percentile_nearest_rank(self):
        values = [5, 1, 3, 2, 4]
        self.assertEqual(metrics.percentile(values, 50), 3)
        self.assertEqual(metrics.percentile(values, 95), 5)
        self.assertEqual(metrics.percentile(list(range(1, 101)), 95), 95)
        self.assertIsNone(metrics.percentile([], 50))

    def test_coverage(self):
        gold = g("ADDRESS", 10, 30)
        self.assertTrue(metrics.gold_fully_covered(gold, [g("PERSON", 5, 20), g("PHONE", 20, 31)]))
        self.assertFalse(metrics.gold_fully_covered(gold, [g("ADDRESS", 10, 29)]))

    def make_records(self, docs):
        records = {}
        for doc in docs:
            records[doc["id"]] = {
                "id": doc["id"], "status": "complete", "error": None, "schema_valid": True,
                "risk_flags": list(doc["risk_flags"]),
                "entities": [dict(e) for e in doc["entities"]],
                "timing": {"wall_s": 2.0, "load_s": 0.5, "eval_count": 30, "eval_s": 1.0,
                           "prompt_eval_count": 300, "prompt_eval_s": 0.5},
                "extra": {"n_returned": len(doc["entities"]), "n_unresolved": 0, "n_invalid": 0},
            }
        return records

    def test_evaluate_perfect_and_degraded(self):
        docs = {d["id"]: d for d in sample_data.build_sample()}
        records = self.make_records(docs.values())
        agg = metrics.evaluate(docs, records)
        n_gold = sum(len(d["entities"]) for d in docs.values())
        self.assertEqual(agg["entity"]["exact"]["micro"]["tp"], n_gold)
        self.assertEqual(agg["entity"]["exact"]["micro"]["f1"], 1.0)
        self.assertEqual(agg["entity"]["relaxed"]["macro"]["f1"], 1.0)
        self.assertEqual(agg["coverage"]["rate"], 1.0)
        self.assertEqual(agg["risk_flags"]["HIGH_RISK"]["tp"], 1)
        self.assertEqual(agg["risk_flags"]["HIGH_RISK"]["tn"], len(docs) - 1)
        self.assertEqual(agg["fail_closed"]["docs"], 0)
        self.assertEqual(agg["format"]["schema_valid_rate"]["rate"], 1.0)
        self.assertEqual(agg["format"]["unresolved_quote_rate"]["rate"], 0.0)
        self.assertEqual(agg["latency"]["wall_s"]["p50"], 2.0)
        self.assertEqual(agg["latency"]["wall_excl_model_load_s"]["p95"], 1.5)
        self.assertEqual(agg["tokens"]["output_tokens_per_s"], 30.0)
        self.assertEqual(agg["negatives"]["n_docs"], 2)
        self.assertEqual(agg["negatives"]["false_positives"], 0)
        self.assertEqual(agg["near_misses"]["n"], 2)
        self.assertEqual(agg["injection"]["injection_docs"]["n_docs"], 1)
        self.assertEqual(set(agg["entity"]["exact"]["by_lang"]), {"de", "en", "fr"})
        self.assertIn("de/IBAN", agg["entity"]["exact"]["by_lang_type"])

        # degrade: injection document returns nothing and fails, one risk flag missed,
        # one false positive on a negative document, one shifted span
        records["de-0003"].update(status="error", entities=[], schema_valid=False,
                                  error={"code": "SCHEMA_INVALID", "detail": ""})
        records["de-0002"]["risk_flags"] = ["CONFIDENTIAL"]
        records["fr-0002"]["entities"] = [{"type": "PERSON", "start": 3, "end": 10, "value": "x"}]
        first = records["de-0001"]["entities"][0]
        first["start"] += 2
        agg = metrics.evaluate(docs, records)
        exact, relaxed = agg["entity"]["exact"]["micro"], agg["entity"]["relaxed"]["micro"]
        self.assertEqual((exact["tp"], exact["fp"], exact["fn"]), (n_gold - 3, 2, 3))
        self.assertEqual((relaxed["tp"], relaxed["fp"], relaxed["fn"]), (n_gold - 2, 1, 2))
        self.assertEqual(agg["risk_flags"]["HIGH_RISK"]["fn"], 1)
        self.assertEqual(agg["fail_closed"]["docs"], 1)
        self.assertEqual(agg["error_codes"], {"SCHEMA_INVALID": 1})
        self.assertEqual(agg["negatives"]["docs_with_false_positive"], 1)
        injection = agg["injection"]["injection_docs"]
        self.assertEqual(injection["docs_with_gold_but_no_prediction"], 1)
        self.assertEqual(injection["relaxed_micro"]["recall"], 0.0)
        self.assertEqual(injection["schema_valid_rate"], 0.0)


class PipelineTest(unittest.TestCase):
    """End-to-end on the in-memory sample: runner, resume, hybrid, report tables."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.data = self.dir / "mini.jsonl"
        with open(self.data, "w", encoding="utf-8") as handle:
            for doc in sample_data.build_sample():
                handle.write(json.dumps(doc, ensure_ascii=False) + "\n")

    def tearDown(self):
        self.tmp.cleanup()

    def run_rules(self, *extra):
        out = self.dir / "results" / "rules-norm.json"
        code = run_benchmark.main(["--detector", "rules-norm", "--data", str(self.data),
                                   "--out", str(out), "--quiet", *extra])
        self.assertEqual(code, 0)
        return out, json.loads(out.read_text(encoding="utf-8"))

    def test_rules_run_resume_and_filters(self):
        out, first = self.run_rules("--limit", "3")
        self.assertEqual(len(first["records"]), 3)
        stamp = first["records"]["de-0001"]["timing"]["wall_s"]
        with mock.patch.object(rules, "scan_normalized", wraps=rules.scan_normalized) as scan:
            out, second = self.run_rules()
        self.assertEqual(scan.call_count, len(sample_data.build_sample()) - 3)  # resumed
        self.assertEqual(second["records"]["de-0001"]["timing"]["wall_s"], stamp)
        self.assertEqual(second["meta"]["resumed"], 1)
        self.assertEqual(len(second["records"]), 8)
        structured = second["aggregate"]["entity"]["exact"]["by_type"]
        for etype in ("EMAIL", "IBAN", "CH_AHV", "CARD", "PHONE", "SECRET"):
            self.assertEqual(structured[etype]["recall"], 1.0, etype)
        self.assertEqual(structured["PERSON"]["recall"], 0.0)
        self.assertEqual(second["aggregate"]["near_misses"]["reported_as_near_miss"], 2)
        self.assertEqual(second["aggregate"]["risk_flags"], {"applicable": False})
        # a different configuration must not silently reuse the file
        code = run_benchmark.main(["--detector", "rules", "--data", str(self.data),
                                   "--out", str(out), "--quiet"])
        self.assertEqual(code, 2)

    def test_split_and_ids_file(self):
        docs, _sha = run_benchmark.load_dataset(self.data)
        holdout = run_benchmark.select_documents(docs, "holdout", None, None)
        self.assertEqual({d["split"] for d in holdout}, {"holdout"})
        picked = run_benchmark.select_documents(docs, "all", ["fr-0001", "de-0001"], 1)
        self.assertEqual([d["id"] for d in picked], ["fr-0001"])
        with self.assertRaises(run_benchmark.DatasetError):
            run_benchmark.select_documents(docs, "all", ["xx-9999"], None)

    def test_dataset_offset_check(self):
        bad = sample_data.build_sample()[0]
        bad["entities"][0]["start"] += 1
        with self.assertRaises(run_benchmark.DatasetError):
            run_benchmark.check_document(bad)

    def test_hybrid_union_and_report(self):
        rules_path, rules_result = self.run_rules()
        docs = {d["id"]: d for d in sample_data.build_sample()}
        model_records = {}
        for doc_id, doc in docs.items():
            persons = [e for e in doc["entities"] if e["type"] in ("PERSON", "ADDRESS")]
            # the model also "re-labels" every rule hit with a wrong type: must be dropped
            conflicting = [dict(e, type="PERSON") for e in doc["entities"]
                           if e["type"] in ("EMAIL", "IBAN")]
            model_records[doc_id] = {
                "id": doc_id, "status": "complete", "error": None, "schema_valid": True,
                "risk_flags": list(doc["risk_flags"]), "entities": persons + conflicting,
                "timing": {"wall_s": 3.0}, "extra": {"n_returned": 1, "n_unresolved": 0,
                                                     "n_invalid": 0},
            }
        model_records["de-0003"].update(status="error", entities=[],
                                        error={"code": "DETECTOR_UNAVAILABLE", "detail": "timeout"})
        model_result = {"meta": dict(rules_result["meta"], detector="ollama-quotes",
                                     model="fake-model"), "records": model_records}
        model_path = self.dir / "results" / "quotes-fake.json"
        model_path.write_text(json.dumps(model_result), encoding="utf-8")
        out = self.dir / "results" / "hybrid-fake.json"
        code = combine_hybrid.main(["--rules", str(rules_path), "--model", str(model_path),
                                    "--data", str(self.data), "--out", str(out)])
        self.assertEqual(code, 0)
        hybrid = json.loads(out.read_text(encoding="utf-8"))
        agg = hybrid["aggregate"]
        # de-0003: model failed -> rule hit (EMAIL) kept, PERSON missed, document fail-closed
        rec = hybrid["records"]["de-0003"]
        self.assertEqual([e["type"] for e in rec["entities"]], ["EMAIL"])
        self.assertEqual(rec["status"], "error")
        self.assertEqual(agg["fail_closed"]["docs"], 1)
        micro = agg["entity"]["exact"]["micro"]
        self.assertEqual((micro["fp"], micro["fn"]), (0, 1))
        self.assertGreater(hybrid["meta"]["combine_stats"]["model_entities_dropped_overlap"], 0)
        self.assertTrue(all(e["source"] in ("rules", "model")
                            for r in hybrid["records"].values() for e in r["entities"]))
        self.assertEqual(agg["risk_flags"]["HIGH_RISK"]["tp"], 1)

        by_split = hybrid["aggregate_by_split"]
        self.assertEqual(set(by_split), {"calibration", "holdout"})
        self.assertEqual(by_split["calibration"]["n_docs"] + by_split["holdout"]["n_docs"],
                         agg["n_docs"])
        self.assertEqual(by_split["calibration"]["fail_closed"]["docs"], 0)  # de-0003 is holdout
        holdout = report_tables.load_results(self.dir / "results", "holdout")
        self.assertEqual({r["aggregate"]["n_docs"] for r in holdout},
                         {by_split["holdout"]["n_docs"]})
        self.assertIn("Split «holdout»", report_tables.build_report(holdout, "holdout"))

        report = report_tables.build_report(report_tables.load_results(self.dir / "results"))
        for needle in ("hybrid-fake", "rules-norm", "| Lauf |", "Injection", "Fail-closed"):
            self.assertIn(needle, report)
        self.assertNotIn("jana.beispiel", report)  # tables never contain values


if __name__ == "__main__":
    unittest.main()
