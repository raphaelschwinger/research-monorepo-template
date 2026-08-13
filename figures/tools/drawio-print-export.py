#!/usr/bin/env python3
"""Export print-ready PDF/PNG from a draw.io SVG export.

Draw.io embeds every text label twice in SVG: as ``foreignObject`` HTML (for
viewers that support it) and as an opaque white-backed PNG ``<image>`` fallback.
Direct draw.io PDF/PNG export uses those raster fallbacks, which show up as
white rectangles in the paper.

This script builds a print-only SVG (raster labels with transparent backgrounds,
no ``foreignObject`` blocks), then renders PDF and PNG via Inkscape.

Usage:
    python figures/tools/drawio-print-export.py in.drawio.svg out.drawio.pdf out.drawio.png

Requires Inkscape on PATH and Pillow (already a project dependency).
"""

from __future__ import annotations

import argparse
import base64
import importlib.util
import io
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

_TOOLS = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "theme_drawio_svg", _TOOLS / "theme-drawio-svg.py"
)
_theme = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(_theme)

FOREIGN_OBJECT_RE = re.compile(r"<foreignObject\b[^>]*>.*?</foreignObject>\s*", re.DOTALL)
EMBEDDED_PNG_RE = re.compile(
    r'(xlink:href="data:image/png;base64,)([^"]+)(")',
)


def _transparentize_png_b64(b64: str) -> str:
    raw = base64.b64decode(b64)
    im = Image.open(io.BytesIO(raw)).convert("RGBA")
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if r > 250 and g > 250 and b > 250:
                px[x, y] = (r, g, b, 0)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def prepare_print_svg(svg: str) -> tuple[str, int]:
    """Return SVG suitable for Inkscape PDF/PNG export."""
    updated, _, _, _, _ = _theme.normalize_svg_text(svg, strip_label_rasters=False)
    updated = FOREIGN_OBJECT_RE.sub("", updated)

    def _repl(m: re.Match[str]) -> str:
        return m.group(1) + _transparentize_png_b64(m.group(2)) + m.group(3)

    updated, n_images = EMBEDDED_PNG_RE.subn(_repl, updated)
    return updated, n_images


def _inkscape_export(
    svg_path: Path, out_path: Path, export_type: str, *, dpi: int | None = None
) -> None:
    cmd = [
        "inkscape",
        str(svg_path),
        f"--export-type={export_type}",
        f"--export-filename={out_path}",
    ]
    if dpi is not None:
        cmd.extend(["--export-dpi", str(dpi)])
    subprocess.run(cmd, check=True)


def export_print_assets(svg_path: Path, pdf_path: Path, png_path: Path) -> int:
    if shutil.which("inkscape") is None:
        print(
            "error: inkscape not found (install with: brew install inkscape)",
            file=sys.stderr,
        )
        return 127

    original = svg_path.read_text(encoding="utf-8")
    print_svg, n_images = prepare_print_svg(original)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_svg = Path(tmp) / "print.svg"
        tmp_svg.write_text(print_svg, encoding="utf-8")
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        png_path.parent.mkdir(parents=True, exist_ok=True)
        _inkscape_export(tmp_svg, pdf_path, "pdf")
        _inkscape_export(tmp_svg, png_path, "png", dpi=192)

    print(
        f"print export  {svg_path.name}  ->  {pdf_path.name}, {png_path.name}  "
        f"({n_images} label raster(s) transparentized)"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("svg", type=Path, help="draw.io SVG export (.drawio.svg)")
    parser.add_argument("pdf", type=Path, help="output PDF path")
    parser.add_argument("png", type=Path, help="output PNG path")
    args = parser.parse_args(argv)

    if not args.svg.is_file():
        print(f"error: SVG not found: {args.svg}", file=sys.stderr)
        return 2

    return export_print_assets(args.svg, args.pdf, args.png)


if __name__ == "__main__":
    raise SystemExit(main())
