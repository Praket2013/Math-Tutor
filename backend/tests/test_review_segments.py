import unittest
from unittest.mock import patch

from app import main
from app.asymptote import AsymptoteRenderError


class ReviewSegmentsTests(unittest.TestCase):
    def test_renders_asymptote_in_saved_solution_segments(self):
        item = {
            "problem": "A problem.",
            "problem_segments": [{"type": "text", "text": "A problem."}],
            "solution": "Derivation. [asy]draw((0,0)--(1,1));[/asy]"
        }
        rendered = [
            {"type": "text", "text": "Derivation. "},
            {"type": "diagram", "svg": "<svg></svg>"}
        ]

        with patch("app.main.render_problem", return_value=rendered) as render:
            changed, can_persist = main.ensure_review_segments([item])

        self.assertTrue(changed)
        self.assertTrue(can_persist)
        self.assertEqual(item["solution_segments"], rendered)
        render.assert_called_once_with(item["solution"])

    def test_failed_solution_render_does_not_expose_raw_asymptote(self):
        source = "Derivation. [asy]draw((0,0)--(1,1));[/asy]"
        item = {
            "problem": "A problem.",
            "problem_segments": [{"type": "text", "text": "A problem."}],
            "solution": source
        }

        with patch(
            "app.main.render_problem",
            side_effect=AsymptoteRenderError("renderer unavailable")
        ):
            changed, can_persist = main.ensure_review_segments([item])

        self.assertTrue(changed)
        self.assertFalse(can_persist)
        self.assertNotIn("[asy]", item["solution_segments"][0]["text"].lower())
        self.assertEqual(
            item["solution_diagram_error"],
            "renderer unavailable"
        )


if __name__ == "__main__":
    unittest.main()
