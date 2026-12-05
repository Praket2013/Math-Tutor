import unittest
import os
import shutil
from pathlib import Path
from unittest.mock import patch

from asymptote import render_asymptote, render_problem


class RenderProblemTests(unittest.TestCase):
    def test_keeps_text_and_renders_diagram_blocks_in_order(self):
        problem = "Before [asy]draw((0,0)--(1,1));[/asy] after."

        with patch("asymptote.render_asymptote", return_value="<svg></svg>") as render:
            segments = render_problem(problem)

        self.assertEqual(
            segments,
            [
                {"type": "text", "text": "Before "},
                {"type": "diagram", "svg": "<svg></svg>"},
                {"type": "text", "text": " after."}
            ]
        )
        render.assert_called_once_with("draw((0,0)--(1,1));")

    def test_keeps_problems_without_diagrams_unchanged(self):
        problem = "Find the value of $x$."

        self.assertEqual(
            render_problem(problem),
            [{"type": "text", "text": problem}]
        )

    @unittest.skipUnless(
        shutil.which("asy")
        or (
            os.environ.get("LOCALAPPDATA")
            and (Path(os.environ["LOCALAPPDATA"]) / "Cygwin" / "bin" / "asy.exe").is_file()
        ),
        "Asymptote is not installed"
    )
    def test_renders_diagram_using_olympiad_module(self):
        svg = render_asymptote(
            "size(200); "
            "draw(Circle((0,0),1)); "
            "draw(rightanglemark((1,0),(0,0),(0,1))); "
            "add(pathticks((0,0)--(2,0), 2)); "
            "MarkAngle((1,0),(0,0),(0,1));"
        )

        self.assertIn("<svg", svg.lower())
        self.assertIn("<path", svg.lower())


if __name__ == "__main__":
    unittest.main()
