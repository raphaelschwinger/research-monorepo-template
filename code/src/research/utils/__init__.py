"""Cross-cutting helpers: seeding, logging, config reporting."""

from __future__ import annotations

import logging
import os
import random

import numpy as np

__all__ = ["get_logger", "seed_everything"]


def get_logger(name: str = "research") -> logging.Logger:
    """A logger that plays nicely with hydra-colorlog's root handler."""
    return logging.getLogger(name)


def seed_everything(seed: int) -> int:
    """Seed every RNG we might touch, and make hashing deterministic.

    Determinism is not a nicety here: CI re-runs the study and asserts the
    committed results are reproduced byte for byte, which is the check that
    keeps figures honest.
    """
    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    # Seeding the legacy global RNG is deliberate: third-party code (sklearn,
    # gymnasium, older torch data pipelines) still reads from it. Your own code
    # should use an explicit `np.random.default_rng(seed)` instead.
    np.random.seed(seed)  # noqa: NPY002

    try:  # torch is an optional extra; seed it only if the ML stack is installed
        import torch
    except ModuleNotFoundError:
        return seed

    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    return seed
