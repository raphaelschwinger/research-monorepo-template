# Study: `example`

The template's worked example. It is synthetic and CPU-only — its job is to
prove that the whole chain works, not to produce a result.

**Delete this study once your own work replaces it**, or keep it as a smoke
test; CI runs it either way.

## What it does

Simulates three "methods" (`baseline`, `pretrained`, `scratch`) over five seeds
and writes the aggregated learning curves to `results/metrics.parquet`. See
`code/src/research/tasks/train.py`.

## Reproduce

```bash
make results                      # or: uv run python -m research.tasks.train study=example
make plots                        # results/metrics.parquet -> docs/paper-example/figures/
make paper PAPER=paper-example
```

The run is deterministic. `make results` on a clean tree must leave
`results/metrics.parquet` unchanged — CI asserts exactly this, which is what
keeps the committed figure honest.

## Contents

| Path | Tracked | What |
|---|---|---|
| `results/metrics.parquet` | yes | aggregated metrics — the figure's only input |
| `figures/fig_learning_curve.py` | yes | renders into `docs/paper-example/figures/` |
| `slurm/train.sbatch` | yes | cluster submission template |
| `logs/` (repo root) | no | raw run output, checkpoints, W&B |

## Cluster

```bash
sbatch code/studies/example/slurm/train.sbatch
```

Edit the account, partition and time limit first — the defaults are
placeholders.
