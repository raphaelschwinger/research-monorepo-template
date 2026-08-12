# `data/`

**Everything that is not code, results or prose goes here**: datasets,
checkpoints, downloaded model weights, W&B offline runs, scratch files.

Its entire contents are gitignored. Only this README is tracked, so that the
directory exists on a fresh clone and `research.paths.data_dir` always resolves.

## Why nothing here is committed

The repository commits *aggregated results* (`code/studies/*/results/*.parquet`,
a few KB) and the figures built from them. That is what makes a paper rebuildable
on any machine without a GPU. Raw inputs and checkpoints are the opposite: large,
regenerable or re-downloadable, and useless in a diff.

If you find yourself wanting to commit something from here, it probably belongs
in `code/studies/<name>/results/` in aggregated form instead.

## Reaching it from code

Never hardcode a path, and never use the working directory — Hydra changes it at
runtime.

```python
from research.paths import repo_root

dataset = repo_root() / "data" / "atari100k"
```

or from a Hydra config, `${paths.data_dir}` (see `code/configs/paths/`).

## In the dev container

`data/` is part of the workspace, and the workspace is bind-mounted into the
container, so it is simply there at
`/workspaces/<repo>/data` — no configuration needed.

**When the data must live on bulk storage** (a server disk rather than the repo
disk), point `RESEARCH_DATA_DIR` at it and uncomment the matching mount in
`.devcontainer/devcontainer.json`:

```bash
export RESEARCH_DATA_DIR=/datahome/you/thisproject
```

That path is then bind-mounted *over* `data/` inside the container, so code and
configs keep referring to `data/` and nothing else changes. There is deliberately
no default: with the mount enabled and the variable unset, the container refuses
to start rather than quietly filling the wrong disk.

## On the cluster

Slurm jobs run outside the container. `code/configs/paths/default_linux.yaml`
sets `data_dir` from `$DATA_DIR`, falling back to this directory:

```bash
export DATA_DIR=/scratch/you/thisproject
sbatch code/studies/<name>/slurm/train.sbatch
```
