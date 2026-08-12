"""Tests for the default study.

These are deliberately about the *contracts the monorepo relies on* — that runs
are deterministic and that aggregation produces the schema figures expect —
rather than about the synthetic maths, which is a placeholder.

Nothing here hardcodes a study name: everything is derived from the composed
config, so renaming the study (as `bootstrap.sh` does) cannot break the tests.

When you replace the example with real work, keep the determinism test: it is
what justifies committing results and figures to git.
"""

from __future__ import annotations

import pandas as pd
import pytest
from hydra import compose, initialize_config_dir

from research.paths import repo_root, results_dir, study_dir
from research.tasks.train import aggregate, run_one

CONFIG_DIR = repo_root() / "code" / "configs"


@pytest.fixture(scope="module")
def cfg():
    with initialize_config_dir(version_base="1.3", config_dir=str(CONFIG_DIR)):
        return compose(config_name="train")


def test_config_composes(cfg):
    assert cfg.study_name, "study_name must be set — figures and results are keyed on it"
    assert study_dir(cfg.study_name).is_dir(), (
        f"code/studies/{cfg.study_name}/ is missing; every study needs a directory "
        f"for its results, figure scripts and slurm scripts"
    )
    assert len(cfg.seeds) > 0
    assert len(cfg.methods) > 0


def test_run_is_deterministic(cfg):
    method = next(iter(cfg.methods))
    first = run_one(method, seed=0, cfg=cfg)
    second = run_one(method, seed=0, cfg=cfg)
    pd.testing.assert_frame_equal(first, second)


def test_different_seeds_differ(cfg):
    method = next(iter(cfg.methods))
    a = run_one(method, seed=0, cfg=cfg)
    b = run_one(method, seed=1, cfg=cfg)
    assert not a["score"].equals(b["score"])


def test_aggregate_schema(cfg):
    method = next(iter(cfg.methods))
    runs = [run_one(method, seed=s, cfg=cfg) for s in (0, 1, 2)]
    summary = aggregate(runs)

    assert list(summary.columns) == ["method", "step", "mean", "std", "n"]
    assert (summary["n"] == 3).all()
    assert len(summary) == cfg.steps


def test_committed_results_match_the_figure_schema(cfg):
    """The committed parquet must stay readable by the figure scripts.

    Guards the seam between `make results` and `make plots`: a schema change in
    the task that is not reflected in the committed results would otherwise only
    surface when someone rebuilds the paper.
    """
    path = results_dir(cfg.study_name) / f"{cfg.results_name}.parquet"
    assert path.is_file(), "run `make results` first"

    data = pd.read_parquet(path)
    assert {"method", "step", "mean", "std"} <= set(data.columns)
    assert len(data) > 0
