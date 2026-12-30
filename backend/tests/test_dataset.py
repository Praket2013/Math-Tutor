import unittest
from unittest.mock import patch

from app.dataset import get_question
from app.asymptote import render_problem


class DatasetQuestionTests(unittest.TestCase):
    def test_adds_a_diagram_for_a_convex_hexagon_prompt_missing_one(self):
        source = {
            "problem": (
                "What is the sum of the interior angles in the convex hexagon shown?"
            ),
            "solution": r"\boxed{720}",
            "level": "Level 1",
            "type": "Geometry"
        }

        with patch("app.dataset.dataset", [source]):
            with patch("app.dataset.random.choice", return_value=source):
                with patch(
                    "app.asymptote.render_asymptote",
                    return_value="<svg></svg>"
                ) as render:
                    question = get_question(subject="Geometry")
                    segments = render_problem(question["problem"])

        self.assertEqual([segment["type"] for segment in segments], ["text", "diagram"])
        self.assertEqual(segments[1]["svg"], "<svg></svg>")
        self.assertIn("cycle", render.call_args[0][0])

    def test_does_not_duplicate_a_diagram_already_in_the_prompt(self):
        existing_diagram = "[asy]draw((0,0)--(1,0)--(0,1)--cycle);[/asy]"
        source = {
            "problem": (
                "A convex hexagon shown below. " + existing_diagram
            ),
            "solution": r"\boxed{720}",
            "level": "Level 1",
            "type": "Geometry"
        }

        with (
            patch("app.dataset.dataset", [source]),
            patch("app.dataset.random.choice", return_value=source)
        ):
            question = get_question(subject="Geometry")

        self.assertEqual(question["problem"], source["problem"])


if __name__ == "__main__":
    unittest.main()
