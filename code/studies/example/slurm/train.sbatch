#!/bin/bash
# Cluster submission template. Modelled on the sbatch scripts already in use
# (BirdJEPA/scripts/train_on_AS2M.slurm) — hand-written sbatch, no submitit.
#
#   sbatch code/studies/example/slurm/train.sbatch
#
# EDIT BEFORE FIRST USE: account, partition/QoS and time limit are placeholders.

#SBATCH --job-name=example
#SBATCH --output=logs/slurm/example-%j.out
#SBATCH --error=logs/slurm/example-%j.err
#SBATCH --time=00:30:00
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=8
#SBATCH --gres=gpu:1
#SBATCH --hint=nomultithread

set -euo pipefail

# Full stack traces from Hydra instead of the one-line summary.
export HYDRA_FULL_ERROR=1
# Keep temp files off the home quota.
export TMPDIR="${SCRATCH:-/tmp}"
# The repo root, so research.paths resolves without depending on the CWD.
export PROJECT_ROOT="$SLURM_SUBMIT_DIR"

cd "$SLURM_SUBMIT_DIR"
mkdir -p logs/slurm

# uv sync is idempotent and fast; running it here means a job never fails
# because someone forgot to update the environment after a lockfile change.
uv sync --extra ml --frozen

srun uv run python -u -O -m research.tasks.train \
  study=example \
  paths=default_linux \
  "$@"
