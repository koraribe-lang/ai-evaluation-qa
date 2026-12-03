import json
import subprocess
import sys
import unittest
from pathlib import Path

from evaluate import evaluate, markdown, validate

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "examples" / "reviews.jsonl"


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.row = {
            "evaluation_id": "E01",
            "model": "demo",
            "rationale": "Synthetic rationale",
            "scores": {"factuality": 4, "instruction_following": 5, "clarity": 5},
        }

    def test_sample_matches_independent_hand_calculation(self):
        with SAMPLE.open(encoding="utf-8") as source:
            report = evaluate(source)
        self.assertEqual(report["quality"]["valid_rate"], 3 / 5)
        self.assertEqual(report["overall"]["pass_rate"], 2 / 3)
        self.assertEqual(report["overall"]["criterion_means"]["factuality"], 11 / 3)
        self.assertEqual(report["by_model"]["demo-a"]["pass_rate"], 1 / 2)
        self.assertEqual(report["by_model"]["demo-b"]["pass_rate"], 1)
        self.assertEqual(report["quality"]["issues"], [
            {"line": 4, "code": "invalid_score"},
            {"line": 5, "code": "duplicate_id"},
        ])

    def test_malformed_and_non_object_rows(self):
        report = evaluate(["{", "[]", "\n"])
        self.assertEqual(report["quality"]["rejections_by_code"],
                         {"invalid_json": 2, "invalid_record": 1})
        self.assertIsNone(report["overall"]["pass_rate"])

    def test_empty(self):
        report = evaluate([])
        self.assertIsNone(report["quality"]["valid_rate"])
        self.assertEqual(report["by_model"], {})

    def test_rejects_boolean_fraction_out_of_range_and_numeric_text(self):
        for value in (True, 4.5, 0, 6, "4", None):
            with self.subTest(value=value):
                self.row["scores"]["factuality"] = value
                self.assertEqual(validate(self.row), "invalid_score")

    def test_requires_exact_rubric_and_nonblank_metadata(self):
        self.assertEqual(validate(dict(self.row, rationale=" ")), "invalid_rationale")
        self.assertEqual(validate(dict(self.row, scores={})), "invalid_rubric")
        self.assertEqual(validate(dict(self.row, model=None)), "invalid_model")

    def test_invalid_row_does_not_reserve_id(self):
        invalid = dict(self.row, rationale="")
        report = evaluate(map(json.dumps, [invalid, self.row]))
        self.assertEqual(report["quality"]["valid"], 1)
        self.assertEqual(report["overall"]["pass_count"], 1)

    def test_duplicate_ids_are_trimmed_and_first_valid_row_wins(self):
        duplicate = dict(self.row, evaluation_id=" E01 ", model="other")
        report = evaluate(map(json.dumps, [self.row, duplicate]))
        self.assertEqual(list(report["by_model"]), ["demo"])
        self.assertEqual(report["quality"]["issues"], [{"line": 2, "code": "duplicate_id"}])

    def test_markdown_escapes_model_names_and_omits_rationale(self):
        self.row["model"] = "demo|<b>\nrow"
        output = markdown(evaluate([json.dumps(self.row)]))
        self.assertIn("demo&#124;&lt;b&gt; row", output)
        self.assertNotIn(self.row["rationale"], output)

    def test_cli_outputs_report_even_when_strict_fails(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "evaluate.py"), str(SAMPLE), "--strict"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["quality"]["rejected"], 2)
