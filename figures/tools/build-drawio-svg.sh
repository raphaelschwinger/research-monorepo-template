#!/usr/bin/env bash
# Export one or more `.drawio` files to SVG via the draw.io desktop CLI,
# then run the normalization pass so the result plays nicely with the
# notes site's light/dark-mode filter.
#
# Usage:
#   figures/tools/build-drawio-svg.sh figures/dqn-algorithm-flow.drawio
#   figures/tools/build-drawio-svg.sh figures/*.drawio
#   figures/tools/build-drawio-svg.sh          # (re)build every .drawio under figures/
#
# Requires:
#   - draw.io desktop app (macOS: `brew install --cask drawio`)
#   - Inkscape (`brew install inkscape`) for PDF/PNG without label white boxes
#   - python3 + Pillow (project dep) for SVG normalization and print export
set -euo pipefail

# Locate the draw.io CLI.
if command -v draw.io >/dev/null 2>&1; then
  DRAWIO=draw.io
elif [ -x "/Applications/draw.io.app/Contents/MacOS/draw.io" ]; then
  DRAWIO="/Applications/draw.io.app/Contents/MacOS/draw.io"
elif [ -x "/Applications/drawio.app/Contents/MacOS/drawio" ]; then
  DRAWIO="/Applications/drawio.app/Contents/MacOS/drawio"
else
  echo "error: draw.io CLI not found. Install with: brew install --cask drawio" >&2
  exit 127
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
FIGURES_DIR="$REPO_ROOT/figures"
NORMALIZE="$REPO_ROOT/figures/tools/theme-drawio-svg.py"
PRINT_EXPORT="$REPO_ROOT/figures/tools/drawio-print-export.py"
# Minimal padding around diagram content (draw.io default border is 0).
DRAWIO_BORDER=0

# Collect inputs.
inputs=()
if [ $# -eq 0 ]; then
  while IFS= read -r -d '' f; do
    inputs+=("$f")
  done < <(find "$FIGURES_DIR" -maxdepth 2 -type f -name "*.drawio" -print0)
else
  inputs=("$@")
fi

if [ ${#inputs[@]} -eq 0 ]; then
  echo "no .drawio files to export" >&2
  exit 0
fi

exported=()
for src in "${inputs[@]}"; do
  if [ ! -f "$src" ]; then
    echo "skip (not a file): $src" >&2
    continue
  fi
  out_svg="${src%.drawio}.drawio.svg"
  out_png="${src%.drawio}.drawio.png"
  out_pdf="${src%.drawio}.drawio.pdf"
  echo "exporting  $src  ->  $out_svg"
  "$DRAWIO" -x -f svg -o "$out_svg" "$src"
  echo "exporting  $src  ->  $out_pdf, $out_png (via Inkscape; transparent label rasters)"
  python3 "$PRINT_EXPORT" "$out_svg" "$out_pdf" "$out_png"
  exported+=("$out_svg")
done

if [ ${#exported[@]} -eq 0 ]; then
  exit 0
fi

echo
echo "normalizing exported SVG(s) for light/dark-mode compatibility..."
python3 "$NORMALIZE" "${exported[@]}"
