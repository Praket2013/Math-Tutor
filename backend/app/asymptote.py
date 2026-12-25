import os
import re
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path


_MAX_SOURCE_SIZE = 100_000
_MAX_SVG_SIZE = 2_000_000
_RENDER_TIMEOUT = 20
_ASY_BLOCK = re.compile(r"\[asy\](.*?)\[/asy\]", re.IGNORECASE | re.DOTALL)
_SIZE_COMMAND = re.compile(r"\bsize\s*\(")
_GRAPH_IMPORT = re.compile(r"\bimport\s+graph\s*;", re.IGNORECASE)
_MATH_IMPORT = re.compile(r"\bimport\s+math\s*;", re.IGNORECASE)
_TRIGMACROS_IMPORT = re.compile(r"\bimport\s+TrigMacros\s*;", re.IGNORECASE)
_OLYMPIAD_IMPORT = re.compile(r"\bimport\s+olympiad\s*;", re.IGNORECASE)
_ASY_MODULES = Path(__file__).with_name("asymptote_modules")


class AsymptoteRenderError(RuntimeError):
    pass


def _find_asymptote():
    # Prefer an explicit executable path, then the common Windows install, then PATH.
    configured_path = os.environ.get("ASYMPTOTE_PATH")
    if configured_path and Path(configured_path).is_file():
        return Path(configured_path)

    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        cygwin_path = Path(local_app_data) / "Cygwin" / "bin" / "asy.exe"
        if cygwin_path.is_file():
            return cygwin_path

    executable = shutil.which("asy")
    if executable:
        return Path(executable)

    raise AsymptoteRenderError(
        "Asymptote was not found. Install it or set ASYMPTOTE_PATH."
    )


@lru_cache(maxsize=64)
def render_asymptote(source):
    # Cache identical diagram sources because rendering invokes an external process.
    if len(source) > _MAX_SOURCE_SIZE:
        raise AsymptoteRenderError("The diagram source is too large to render.")

    executable = _find_asymptote()
    environment = os.environ.copy()
    environment["PATH"] = (
        str(executable.parent) + os.pathsep + environment.get("PATH", "")
    )

    with tempfile.TemporaryDirectory(prefix="math-tutor-asy-") as directory:
        source_path = Path(directory) / "diagram.asy"
        output_path = Path(directory) / "diagram.svg"
        # Render in an isolated folder and copy helper modules so imports stay local.
        if _ASY_MODULES.is_dir():
            for module in _ASY_MODULES.glob("*.asy"):
                shutil.copy2(module, directory)

        # Add standard imports and a default canvas only when the question omitted them.
        if re.search(r"\b(?:Arc|Circle)\s*\(", source) and not _GRAPH_IMPORT.search(source):
            source = "import graph;\n" + source
        if _TRIGMACROS_IMPORT.search(source) and not _MATH_IMPORT.search(source):
            source = "import math;\n" + source
        if not _OLYMPIAD_IMPORT.search(source):
            source = "import olympiad;\n" + source
        if not _SIZE_COMMAND.search(source):
            source = "size(200);\n" + source
        source_path.write_text(source, encoding="utf-8")

        try:
            # Safe mode and a timeout limit what a question can do and how long it can run.
            result = subprocess.run(
                [
                    str(executable),
                    "-safe",
                    "-f",
                    "svg",
                    "-o",
                    "diagram",
                    "diagram.asy"
                ],
                cwd=directory,
                env=environment,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=_RENDER_TIMEOUT,
                check=False
            )
        except subprocess.TimeoutExpired as error:
            raise AsymptoteRenderError(
                f"Diagram rendering timed out after {_RENDER_TIMEOUT} seconds."
            ) from error

        if result.returncode != 0 or not output_path.is_file():
            # Keep diagnostics useful without returning arbitrarily long compiler output.
            details = result.stderr.strip() or result.stdout.strip()
            if details:
                details = details.splitlines()[-1][:300]
                raise AsymptoteRenderError(
                    f"Could not render the diagram: {details}"
                )
            raise AsymptoteRenderError("Asymptote could not render the diagram.")

        if output_path.stat().st_size > _MAX_SVG_SIZE:
            raise AsymptoteRenderError("The rendered diagram is too large.")

        svg = output_path.read_text(encoding="utf-8")
        if "<svg" not in svg.lower():
            raise AsymptoteRenderError("Asymptote did not produce a valid SVG.")
        return svg


def render_problem(problem):
    segments = []
    position = 0

    # Split around Asymptote blocks so the frontend can preserve text/diagram order.
    for match in _ASY_BLOCK.finditer(problem):
        if match.start() > position:
            segments.append({
                "type": "text",
                "text": problem[position:match.start()]
            })
        segments.append({
            "type": "diagram",
            "svg": render_asymptote(match.group(1))
        })
        position = match.end()

    if position < len(problem) or not segments:
        segments.append({"type": "text", "text": problem[position:]})

    return segments
