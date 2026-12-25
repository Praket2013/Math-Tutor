import unittest
import os
import shutil
from pathlib import Path
from unittest.mock import patch

from app.asymptote import render_asymptote, render_problem


class RenderProblemTests(unittest.TestCase):
    def test_keeps_text_and_renders_diagram_blocks_in_order(self):
        problem = "Before [asy]draw((0,0)--(1,1));[/asy] after."

        with patch("app.asymptote.render_asymptote", return_value="<svg></svg>") as render:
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

    # These integration cases invoke the installed compiler and bundled helper modules.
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
            "MarkAngle((1,0),(0,0),(0,1)); "
            "draw(Arc((0,0),1,0,90)); "
            "draw(Arc((0,0),(1,0),(0,1)));"
        )

        self.assertIn("<svg", svg.lower())
        self.assertIn("<path", svg.lower())

    @unittest.skipUnless(
        shutil.which("asy")
        or (
            os.environ.get("LOCALAPPDATA")
            and (Path(os.environ["LOCALAPPDATA"]) / "Cygwin" / "bin" / "asy.exe").is_file()
        ),
        "Asymptote is not installed"
    )
    def test_renders_diagram_using_trigmacros_module(self):
        svg = render_asymptote(
            "import TrigMacros; "
            "size(200); "
            "real f(real x) { return csc(x); } "
            "draw(graph(f,-pi,-0.1)); "
            "trig_axes(-pi,pi,-3,3,pi/2,1); "
            "rm_trig_labels(-2,2,1);"
        )

        self.assertIn("<svg", svg.lower())
        self.assertIn("<path", svg.lower())

    @unittest.skipUnless(
        shutil.which("asy")
        or (
            os.environ.get("LOCALAPPDATA")
            and (Path(os.environ["LOCALAPPDATA"]) / "Cygwin" / "bin" / "asy.exe").is_file()
        ),
        "Asymptote is not installed"
    )
    def test_renders_diagram_using_cse5_module(self):
        svg = render_asymptote(
            "import cse5; "
            "size(100); "
            "add(grid(2,2)); "
            "D((0,0)--(2,2)); "
            "pair P=MP(\"P\",(1,1),NE); "
            "pair Q=MP(\"Q\",(0,0),SW); "
            "dot(IP(P--Q,(0,1)--(1,0)));"
        )

        self.assertIn("<svg", svg.lower())
        self.assertIn("<path", svg.lower())


if __name__ == "__main__":
    unittest.main()
