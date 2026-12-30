"""Unit and CLI coverage for GroundCheck AI."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from examples.cases import CASES
from groundcheck import check_groundedness

ROOT = Path(__file__).resolve().parents[1]


class CheckerTests(unittest.TestCase):
    def verdicts(self, reference: str, answer: str) -> list[str]:
        return [result.verdict for result in check_groundedness(reference, answer).claims]

    def test_three_synthetic_examples(self) -> None:
        for name, case in CASES.items():
            with self.subTest(name=name):
                self.assertEqual(self.verdicts(case["reference"], case["answer"]), case["expected"])

    def test_empty_inputs_and_zero_claim_score(self) -> None:
        result = check_groundedness("", "  \n ")
        self.assertEqual(result.claims, [])
        self.assertEqual(result.groundedness_score, 0.0)
        self.assertEqual(check_groundedness("policy", "A fact.").claims[0].verdict, "UNSUPPORTED")

    def test_numeric_mismatch_is_contradicted(self) -> None:
        self.assertEqual(self.verdicts("Staff may take up to 5 days of leave.", "Staff may take up to 10 days of leave."), ["CONTRADICTED"])

    def test_negation_conflict_is_contradicted(self) -> None:
        self.assertEqual(self.verdicts("Contractors may access the archive.", "Contractors may not access the archive."), ["CONTRADICTED"])

    def test_dropped_policy_condition_is_unsupported(self) -> None:
        self.assertEqual(self.verdicts("Staff may work remotely only with manager approval.", "Staff may work remotely."), ["UNSUPPORTED"])

    def test_unrelated_claim_is_unsupported(self) -> None:
        self.assertEqual(self.verdicts("Travel expenses require receipts.", "The office has blue walls."), ["UNSUPPORTED"])

    def test_misleading_high_overlap_does_not_support_wrong_subject(self) -> None:
        self.assertEqual(self.verdicts("Managers may approve travel expenses for staff.", "Staff may approve travel expenses for managers."), ["UNSUPPORTED"])

    def test_contrastive_compound_is_split_without_losing_claims(self) -> None:
        result = check_groundedness("Staff may request leave. Contractors may not request leave.", "Staff may request leave, but contractors may request leave.")
        self.assertEqual([item.verdict for item in result.claims], ["SUPPORTED", "CONTRADICTED"])
        self.assertEqual(len(result.claims), 2)

    def test_simple_paraphrase_is_supported(self) -> None:
        self.assertEqual(self.verdicts("Employees may request up to five days of paid volunteer leave each year.", "Staff can ask for as many as five days of paid volunteer leave per year."), ["SUPPORTED"])

    def test_exact_or_lower_quantity_is_supported_by_explicit_maximum(self) -> None:
        reference = "Technicians may reserve up to 5 calibration slots each week."
        self.assertEqual(self.verdicts(reference, "Technicians may reserve 5 calibration slots each week."), ["SUPPORTED"])
        self.assertEqual(self.verdicts(reference, "Technicians may reserve 3 calibration slots each week."), ["SUPPORTED"])
        self.assertEqual(self.verdicts(reference, "Technicians may reserve calibration slots each week."), ["UNSUPPORTED"])

    def test_result_has_claim_evidence_and_reason(self) -> None:
        item = check_groundedness("Staff must file a form.", "Staff must file a form.").claims[0]
        self.assertEqual(item.claim, "Staff must file a form.")
        self.assertTrue(item.evidence)
        self.assertTrue(item.reason)

    def test_cli_direct_json_and_examples(self) -> None:
        direct = subprocess.run([sys.executable, "-m", "groundcheck", "--reference", "Staff must file a form.", "--answer", "Staff must file a form.", "--json"], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(direct.stdout)["claims"][0]["verdict"], "SUPPORTED")
        for name, case in CASES.items():
            completed = subprocess.run([sys.executable, "-m", "groundcheck", "--example", name, "--json"], cwd=ROOT, capture_output=True, text=True, check=True)
            self.assertEqual([x["verdict"] for x in json.loads(completed.stdout)["claims"]], case["expected"])

    def test_cli_file_inputs(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            reference = Path(folder) / "policy.txt"
            answer = Path(folder) / "answer.txt"
            reference.write_text("Staff must file a form.", encoding="utf-8")
            answer.write_text("Staff must file a form.", encoding="utf-8")
            completed = subprocess.run([sys.executable, "-m", "groundcheck", "--reference-file", str(reference), "--answer-file", str(answer), "--json"], cwd=ROOT, capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(completed.stdout)["claims"][0]["verdict"], "SUPPORTED")

    def test_cli_accepts_empty_direct_text(self) -> None:
        completed = subprocess.run([sys.executable, "-m", "groundcheck", "--reference", "policy", "--answer", "", "--json"], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(completed.stdout), {"claims": [], "groundedness_score": 0.0})

    def test_independent_lab_policy_adversarial_cases(self) -> None:
        reference = (
            "A lab key may be issued only after the safety briefing. "
            "Lab keys must be returned within 24 hours of checkout. "
            "Chemical inventory logs must be retained for 90 days."
        )
        cases = [
            ("A safety briefing may be issued only after a lab key.", "UNSUPPORTED"),
            ("A lab key may be issued.", "UNSUPPORTED"),
            ("Lab keys must be returned within 24 days of checkout.", "CONTRADICTED"),
            ("Chemical inventory logs must not be retained for 90 days.", "CONTRADICTED"),
            ("Chemical inventory logs must be retained for 30 days.", "CONTRADICTED"),
            ("Employees may park bicycles in the courtyard.", "UNSUPPORTED"),
            ("Lab keys may be returned within 24 hours of checkout.", "UNSUPPORTED"),
        ]
        for answer, expected in cases:
            with self.subTest(answer=answer):
                result = check_groundedness(reference, answer).claims[0]
                self.assertEqual(result.verdict, expected)
                self.assertTrue(result.evidence)
                self.assertTrue(result.reason)

    def test_compound_claim_keeps_both_independent_facts(self) -> None:
        reference = "Lab keys must be returned within 24 hours of checkout. Inventory logs must be retained for 90 days."
        result = check_groundedness(reference, "Lab keys must be returned within 24 hours, but inventory logs must be retained for 90 days.")
        self.assertEqual([item.verdict for item in result.claims], ["SUPPORTED", "SUPPORTED"])

    def test_unrelated_quantity_does_not_become_contradiction(self) -> None:
        reference = "Staff may receive 5 transit credits each month."
        result = check_groundedness(reference, "Staff may receive 10 vacation days each month.").claims[0]
        self.assertEqual(result.verdict, "UNSUPPORTED")
        self.assertIn("does not establish", result.reason)

    def test_conflicting_evidence_is_reported_as_unsupported(self) -> None:
        reference = "A lab key must be returned within 24 hours of checkout. A lab key must be returned within 48 hours of checkout."
        result = check_groundedness(reference, "A lab key must be returned within 24 hours of checkout.").claims[0]
        self.assertEqual(result.verdict, "UNSUPPORTED")
        self.assertIn("conflicting evidence", result.reason)
        self.assertIn("24 hours", result.evidence or "")
        self.assertIn("48 hours", result.evidence or "")

    def test_supported_and_contradicted_reasons_match_verdict(self) -> None:
        supported = check_groundedness("A lab key must be returned within 24 hours.", "A lab key must be returned within 24 hours.").claims[0]
        contradicted = check_groundedness("A lab key must be returned within 24 hours.", "A lab key must be returned within 48 hours.").claims[0]
        self.assertIn("aligns", supported.reason)
        self.assertIn("different quantity or unit", contradicted.reason)

    def test_example_mode_rejects_mixed_input_sources(self) -> None:
        completed = subprocess.run([sys.executable, "-m", "groundcheck", "--example", "supported", "--answer", "test"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(completed.returncode, 2)
        self.assertIn("cannot be combined", completed.stderr)


if __name__ == "__main__":
    unittest.main()
