#!/usr/bin/env python3
"""Learning curves for the example study -> docs/paper-example/figures/learning_curve.pdf

This is the template for every data-driven figure in the repo. The shape to
copy:

    1. read ONLY from committed, aggregated results (never from logs/ or a
       live run) — so the figure rebuilds on any laptop, in CI, without a GPU;
    2. declare those files in `inputs=` so provenance is recorded and
       `make check-generated` can tell you when the figure has gone stale;
    3. name the target document, so the PDF lands where LaTeX (and Overleaf)
       will find it.

Run directly, or via `make plots` which executes every
`code/studies/*/figures/*.py`.
"""

from __future__ import annotations

import pandas as pd

from research.paths import results_dir
from research.plotting import figure, save_figure

STUDY = "example"
DOCUMENT = "paper-example"


def main() -> None:
    source = results_dir(STUDY) / "metrics.parquet"
    data = pd.read_parquet(source)

    fig, ax = figure(width=3.3, height=2.2)

    for method, group in data.groupby("method", sort=True):
        ax.plot(group.step, group["mean"], label=method)
        ax.fill_between(
            group.step,
            group["mean"] - group["std"],
            group["mean"] + group["std"],
            alpha=0.18,
            linewidth=0,
        )

    ax.set_xlabel("training step")
    ax.set_ylabel("score")
    ax.set_xlim(0, data.step.max())
    ax.set_ylim(0, None)
    ax.legend(frameon=False, loc="lower right")

    save_figure(fig, "learning_curve", DOCUMENT, inputs=[source], script=__file__)


if __name__ == "__main__":
    main()
