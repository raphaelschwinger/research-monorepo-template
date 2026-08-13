# Figures

Two kinds of figure live in this repository, in two different places.

## 1. Schematics — here (`figures/`)

Hand-authored draw.io diagrams: architectures, conceptual figures, pipelines.
Shared across documents.

```bash
make drawio          # export every figures/*.drawio -> .svg .png .pdf
make check-figures   # verify the SVG exports are normalized
```

Commit **both** the `.drawio` source and its exports. LaTeX includes the `.pdf`
(or `.png`), never the `.drawio`. `make drawio` (and `make paper`) copy each
`.drawio.pdf` into any `docs/<document>/figures/` that includes it.

`tools/emit_drawio.py` additionally lets you *generate* a `.drawio` file from a
script while keeping it editable by hand afterwards — useful for diagrams with
repetitive structure.

### Style rules

Canonical style keys are in `tools/drawio_styles.py` (dict `S`); import from it
rather than inventing colours.

| Rule | Value |
|---|---|
| Hand-drawn look | `sketch=1;curveFitting=1;jiggle=2` on every shape and edge |
| Typography | `fontFamily=Helvetica`, `fontSize=14` minimum |
| Fills | white or transparent; never an opaque full-page background rect |
| Strokes | black by default |
| Accents (stroke only) | `#6c8ebf` `#82b366` `#d79b00` `#b85450` `#9673a6` |

The accent palette is chosen to survive a CSS dark-mode
`filter: invert(1) hue-rotate(180deg)`, which is what the notes site applies.
`tools/theme-drawio-svg.py` enforces this on export; `--check` mode fails if an
export has drifted.

Requires the draw.io desktop CLI (`brew install --cask drawio`) and Inkscape
(`brew install inkscape`) for PDF/PNG export without opaque label backgrounds.

## 2. Data plots — `code/studies/<study>/figures/`

Rendered from committed results by `make plots`, straight into
`docs/<document>/figures/`. They are **not** stored here, because they belong to
the document that displays them and must be pushed to Overleaf with it.

See the root `AGENTS.md`, "Figures", for the rules those scripts must follow.
