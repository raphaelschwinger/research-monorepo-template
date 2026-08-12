"""Runnable experiment entry points.

Each task is a Hydra application: `@hydra.main` over `code/configs/`, writing
run-scoped output into the gitignored `logs/` tree and *aggregated* results
into `code/studies/<study>/results/`, which is committed.

Add real tasks alongside `train.py`; keep the same contract so that
`make results` stays a single command.
"""
