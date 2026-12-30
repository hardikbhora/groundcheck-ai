"""Headless Streamlit interaction checks (skipped if the UI dependency is absent)."""

from __future__ import annotations

import unittest
from pathlib import Path

try:
    from streamlit.testing.v1 import AppTest
except ModuleNotFoundError:
    AppTest = None  # type: ignore[assignment,misc]

from examples.cases import CASES

ROOT = Path(__file__).resolve().parents[1]
APP_PATH = ROOT / "app.py"


@unittest.skipIf(AppTest is None, "Streamlit is not installed in this Python environment")
class StreamlitAppTests(unittest.TestCase):
    def _assert_analysis(self, app_test: object, supported: int, unsupported: int, contradicted: int) -> None:
        self.assertFalse(app_test.exception)  # type: ignore[attr-defined]
        metrics = {metric.label: metric.value for metric in app_test.metric}  # type: ignore[attr-defined]
        self.assertEqual(str(metrics["Supported"]), str(supported))
        self.assertEqual(str(metrics["Unsupported"]), str(unsupported))
        self.assertEqual(str(metrics["Contradicted"]), str(contradicted))

    def test_examples_and_custom_input(self) -> None:
        assert AppTest is not None
        expected_counts = {
            "supported": (2, 0, 0),
            "unsupported": (0, 2, 0),
            "mixed": (1, 0, 1),
        }
        for name in CASES:
            with self.subTest(example=name):
                app_test = AppTest.from_file(str(APP_PATH)).run(timeout=20)
                app_test.selectbox(key="selected_demo").set_value(name).run(timeout=20)
                app_test.button(key="load_example").click().run(timeout=20)
                app_test.button(key="analyze").click().run(timeout=20)
                self._assert_analysis(app_test, *expected_counts[name])

        app_test = AppTest.from_file(str(APP_PATH)).run(timeout=20)
        app_test.text_area(key="reference_text").set_value("A lab key must be returned within 24 hours.").run(timeout=20)
        app_test.text_area(key="answer_text").set_value("A lab key must be returned within 48 hours.").run(timeout=20)
        app_test.button(key="analyze").click().run(timeout=20)
        self._assert_analysis(app_test, 0, 0, 1)
        self.assertTrue(any("different quantity or unit" in item.value for item in app_test.markdown))

        app_test.text_area(key="answer_text").set_value("").run(timeout=20)
        app_test.button(key="analyze").click().run(timeout=20)
        metrics = {metric.label: metric.value for metric in app_test.metric}
        self.assertEqual(metrics["Groundedness"], "N/A")
        self.assertEqual(str(metrics["Total claims"]), "0")


if __name__ == "__main__":
    unittest.main()
