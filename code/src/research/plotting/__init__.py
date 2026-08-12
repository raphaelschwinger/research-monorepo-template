"""Shared figure style and the `save_figure` entry point.

Every data-driven figure in every document goes through `save_figure`. That
buys three things the monorepo depends on:

1.  **One visual language.** `apply_style()` is applied on import, so figures
    from different studies look like they belong in the same paper.

2.  **Byte-stable PDFs.** Timestamps are stripped and fonts embedded as
    TrueType. Without this, rebuilding an unchanged figure produces a different
    file every time and the committed PDFs churn in git on every `make plots`.

3.  **Provenance.** Each figure records the scripts and data files it was built
    from, with content hashes, into `docs/<doc>/figures/.provenance.json`.
    `tools/check_generated.py` reads that back and fails when a figure is stale.
    This is what makes "the paper's numbers came from this code" checkable.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from pathlib import Path

import matplotlib

# Non-interactive backend: figures are built in CI and over SSH, never shown.
matplotlib.use("Agg")

import matplotlib.pyplot as plt

from research.paths import figures_dir, repo_root

__all__ = ["COLORS", "apply_style", "figure", "save_figure"]

# Accent palette shared with the draw.io schematics (figures/tools/drawio_styles.py),
# so hand-drawn diagrams and data plots use the same colours.
COLORS = {
    "blue": "#6c8ebf",
    "green": "#82b366",
    "orange": "#d79b00",
    "red": "#b85450",
    "purple": "#9673a6",
    "grey": "#666666",
}

PROVENANCE_FILENAME = ".provenance.json"


def apply_style() -> None:
    """Apply the repo-wide matplotlib style. Idempotent."""
    plt.rcParams.update(
        {
            # Determinism: TrueType fonts, no timestamps (see savefig metadata).
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.hashsalt": "research-monorepo",
            # Typography sized for a two-column paper at ~3.3in width.
            # DejaVu Sans and nothing else: it ships *inside* matplotlib, so the
            # same font file is embedded on a laptop and in CI. Preferring a
            # system font (Helvetica, Arial) silently changes the embedded font
            # with the machine, and the committed PDF stops being reproducible.
            "font.family": "sans-serif",
            "font.sans-serif": ["DejaVu Sans"],
            "font.size": 9,
            "axes.titlesize": 9,
            "axes.labelsize": 9,
            "legend.fontsize": 8,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            # Restrained frame: no top/right spines, light grid.
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.3,
            "grid.linewidth": 0.5,
            "axes.prop_cycle": plt.cycler(color=list(COLORS.values())),
            "figure.constrained_layout.use": True,
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.02,
            "lines.linewidth": 1.5,
        }
    )


apply_style()


def figure(width: float = 3.3, height: float = 2.2, **kwargs):
    """A figure sized for one column of a two-column paper (inches)."""
    return plt.subplots(figsize=(width, height), **kwargs)


def _record_provenance(
    target: Path,
    document: str,
    inputs: Sequence[Path],
    script: Path | None,
) -> None:
    from hashlib import sha256

    root = repo_root()
    directory = target.parent
    path = directory / PROVENANCE_FILENAME

    data: dict = {}
    if path.is_file():
        data = json.loads(path.read_text())

    def digest(file: Path) -> str:
        h = sha256()
        with file.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()

    data[target.name] = {
        "document": document,
        "script": script.resolve().relative_to(root).as_posix() if script else None,
        "inputs": {
            file.resolve().relative_to(root).as_posix(): digest(file)
            for file in sorted(Path(f).resolve() for f in inputs)
        },
    }

    # No timestamp field: it would make this file churn on every rebuild.
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def save_figure(
    fig,
    name: str,
    document: str,
    inputs: Iterable[str | Path] = (),
    script: str | Path | None = None,
    close: bool = True,
) -> Path:
    """Write `fig` into `docs/<document>/figures/<name>.pdf` and record provenance.

    Args:
        fig: the matplotlib Figure.
        name: figure basename, without extension (e.g. ``"learning_curve"``).
        document: document directory name under ``docs/`` (e.g. ``"paper-example"``).
        inputs: data files this figure was built from. Recorded with content
            hashes so `make check-generated` can detect staleness. Passing
            nothing means the figure claims no data dependency — correct for a
            purely illustrative plot, wrong for anything reporting results.
        script: the script that produced the figure; defaults to the caller's
            ``__file__`` when invoked from a module.
        close: close the figure afterwards (avoids leaking figures in loops).

    Returns:
        The path written.
    """
    if script is None:
        import inspect

        frame = inspect.stack()[1]
        script = frame.filename

    target = figures_dir(document) / f"{name}.pdf"
    resolved_inputs = [Path(p) for p in inputs]
    for file in resolved_inputs:
        if not file.is_file():
            raise FileNotFoundError(f"declared figure input does not exist: {file}")

    # `CreationDate: None` strips the timestamp, making the PDF byte-stable
    # across rebuilds. Without it every `make plots` dirties the git tree.
    fig.savefig(target, format="pdf", metadata={"CreationDate": None})

    _record_provenance(target, document, resolved_inputs, Path(script))

    if close:
        plt.close(fig)

    print(f"wrote {target.relative_to(repo_root())}")
    return target
