"""Locating things in the monorepo from inside experiment code.

Hydra changes the working directory at runtime, so nothing here may rely on
`Path.cwd()`. The repo root is found by walking up from this file until a
directory containing both `references.bib` and `docs/` appears — the same rule
`tools/_common.py` uses, so the two agree by construction.
"""

from __future__ import annotations

from pathlib import Path


def repo_root() -> Path:
    """Absolute path of the monorepo root."""
    for candidate in Path(__file__).resolve().parents:
        if (candidate / "references.bib").is_file() and (candidate / "docs").is_dir():
            return candidate
    raise RuntimeError(
        "could not locate the monorepo root: no ancestor directory contains "
        "both references.bib and docs/"
    )


def study_dir(name: str) -> Path:
    """`code/studies/<name>/` — configs, results and figure scripts for one study."""
    path = repo_root() / "code" / "studies" / name
    if not path.is_dir():
        raise FileNotFoundError(f"no study directory at {path}")
    return path


def results_dir(study: str) -> Path:
    """Where aggregated, committed results live. Created if absent.

    Only small aggregated artefacts belong here (metrics tables, summary
    statistics). Raw runs, checkpoints and W&B output go to `logs/`, which is
    gitignored.
    """
    path = study_dir(study) / "results"
    path.mkdir(parents=True, exist_ok=True)
    return path


def document_dir(name: str) -> Path:
    """`docs/<name>/` — a paper, thesis or topic advertisement."""
    path = repo_root() / "docs" / name
    if not path.is_dir():
        raise FileNotFoundError(f"no document directory at {path}")
    return path


def figures_dir(document: str) -> Path:
    """`docs/<document>/figures/` — tracked figure PDFs. Created if absent."""
    path = document_dir(document) / "figures"
    path.mkdir(parents=True, exist_ok=True)
    return path
