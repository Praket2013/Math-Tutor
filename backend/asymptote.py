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
_OLYMPIAD_IMPORT = re.compile(r"\bimport\s+olympiad\s*;", re.IGNORECASE)
_ASY_MODULES = Path(__file__).with_name("asymptote_modules")


class AsymptoteRenderError(RuntimeError):
    pass


def _find_asymptote():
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
        olympiad_module = _ASY_MODULES / "olympiad.asy"
        if olympiad_module.is_file():
            shutil.copy2(olympiad_module, directory)
        if re.search(r"\bCircle\s*\(", source) and not _GRAPH_IMPORT.search(source):
            source = "import graph;\n" + source
        if not _OLYMPIAD_IMPORT.search(source):
            source = "import olympiad;\n" + source
        if not _SIZE_COMMAND.search(source):
            source = "size(200);\n" + source
        source_path.write_text(source, encoding="utf-8")

        try:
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
