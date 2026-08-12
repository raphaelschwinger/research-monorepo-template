"""The template's worked example: a synthetic, deterministic learning-curve study.

This is a *placeholder for a real training run*. It exists so that every wire
in the monorepo — Hydra config → run → aggregated results → figure → paper —
is exercised end to end, on CPU, in a few seconds, in CI. Replace the body of
`run_one()` with real training; keep the contract:

    * read everything from the Hydra config, nothing from argv or the CWD
    * write per-run detail into the gitignored run directory
    * write ONE aggregated table into `code/studies/<study>/results/`
    * be deterministic given `seed`

Run it:

    uv run python -m research.tasks.train                    # defaults
    uv run python -m research.tasks.train study=example      # a named study
    uv run python -m research.tasks.train seeds=[0,1,2,3,4]  # override anything
"""

from __future__ import annotations

import hydra
import numpy as np
import pandas as pd
from omegaconf import DictConfig, OmegaConf

from research.paths import results_dir
from research.utils import get_logger, seed_everything

log = get_logger(__name__)

# Decimals kept in the committed results table. See `aggregate()`.
RESULT_DECIMALS = 6


def run_one(method: str, seed: int, cfg: DictConfig) -> pd.DataFrame:
    """Simulate one training run and return its per-step metrics.

    Stands in for a real training loop. The 'learning curve' is an exponential
    approach to a method-specific asymptote plus seeded noise, which is enough
    to produce a figure with the shape of a real result — bands, crossings and
    all — without a GPU.
    """
    rng = np.random.default_rng(seed)
    params = cfg.methods[method]

    steps = np.arange(cfg.steps)
    signal = params.asymptote * (1.0 - np.exp(-steps / params.timescale))
    noise = rng.normal(0.0, params.noise, size=cfg.steps)
    # Smooth the noise so the curve looks like a training run, not static.
    kernel = np.ones(cfg.smoothing) / cfg.smoothing
    noise = np.convolve(noise, kernel, mode="same")

    return pd.DataFrame(
        {
            "method": method,
            "seed": seed,
            "step": steps,
            "score": np.clip(signal + noise, 0.0, None),
        }
    )


def aggregate(runs: list[pd.DataFrame]) -> pd.DataFrame:
    """Collapse per-seed runs into the small table the figures are built from.

    Only this aggregate is committed. Per-seed raw output stays in the
    gitignored run directory: it is large, uninteresting once summarized, and
    regenerable from the seed.
    """
    frame = pd.concat(runs, ignore_index=True)
    summary = (
        frame.groupby(["method", "step"], as_index=False)["score"]
        .agg(mean="mean", std="std", n="count")
        .sort_values(["method", "step"], ignore_index=True)
    )
    # Stable dtypes keep the parquet byte-identical across runs and platforms.
    summary["n"] = summary["n"].astype("int32")
    summary["step"] = summary["step"].astype("int32")
    # Bit-identical floats are NOT portable: numpy dispatches reductions and dot
    # products to whatever BLAS the wheel found (Accelerate on macOS, OpenBLAS
    # in CI), and the summation orders differ, so the same computation lands a
    # few ULP apart on different machines. Quantizing here is what makes the
    # committed table byte-identical everywhere — which is what CI checks. Any
    # study writing floats must do the same; RESULT_DECIMALS is far beyond the
    # precision any of these numbers actually carry.
    floats = summary.select_dtypes("float").columns
    summary[floats] = summary[floats].round(RESULT_DECIMALS)
    return summary


@hydra.main(version_base="1.3", config_path="../../../configs", config_name="train")
def main(cfg: DictConfig) -> None:
    log.info("config:\n%s", OmegaConf.to_yaml(cfg, resolve=True))

    runs = []
    for method in cfg.methods:
        for seed in cfg.seeds:
            seed_everything(int(seed))
            log.info("running method=%s seed=%s", method, seed)
            runs.append(run_one(method, int(seed), cfg))

    summary = aggregate(runs)

    target = results_dir(cfg.study_name) / f"{cfg.results_name}.parquet"
    # Fixed compression and no index: parquet is only byte-stable if we pin
    # these, and byte-stability is what lets CI assert reproducibility.
    summary.to_parquet(target, index=False, compression="snappy")
    log.info("wrote %s (%d rows)", target, len(summary))

    final = summary[summary.step == summary.step.max()]
    for row in final.itertuples():
        log.info("final  %-12s %.3f ± %.3f", row.method, row.mean, row.std)


if __name__ == "__main__":
    main()
