"""Shared helpers for the repo-level tooling in `tools/`.

These scripts run with the repo's uv environment (`uv run python tools/...`)
but deliberately keep their imports minimal so that `check_generated.py` can
run as a pre-commit hook without a heavy dependency tree.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

PROVENANCE_FILENAME = ".provenance.json"


def repo_root() -> Path:
    """Absolute path of the monorepo root (the directory holding references.bib)."""
    here = Path(__file__).resolve()
    for candidate in (here.parent.parent, *here.parents):
        if (candidate / "references.bib").is_file() and (candidate / "docs").is_dir():
            return candidate
    raise SystemExit("error: could not locate the monorepo root (no references.bib found)")


def root_bib(root: Path | None = None) -> Path:
    return (root or repo_root()) / "references.bib"


def paper_dirs(root: Path | None = None) -> list[Path]:
    """Every document directory that participates in bib materialization.

    A directory qualifies if it contains a `main.tex`. That covers papers,
    theses and topic advertisements alike without a registry to keep in sync.
    """
    root = root or repo_root()
    return sorted(p.parent for p in (root / "docs").glob("*/main.tex"))


def rel(path: Path, root: Path | None = None) -> str:
    """Repo-relative POSIX path, for stable output and stable provenance files."""
    return path.resolve().relative_to((root or repo_root()).resolve()).as_posix()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_provenance(figures_dir: Path) -> dict:
    path = figures_dir / PROVENANCE_FILENAME
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise SystemExit(f"error: {path} is not valid JSON: {exc}") from exc


def write_provenance(figures_dir: Path, data: dict) -> None:
    path = figures_dir / PROVENANCE_FILENAME
    figures_dir.mkdir(parents=True, exist_ok=True)
    # sort_keys + trailing newline keeps the diff minimal and the file stable.
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def git(*args: str, cwd: Path | None = None, check: bool = True) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=cwd or repo_root(),
        capture_output=True,
        text=True,
        check=False,
    )
    if check and result.returncode != 0:
        sys.stderr.write(result.stdout + result.stderr)
        raise SystemExit(f"error: git {' '.join(args)} failed with code {result.returncode}")
    return result.stdout.strip()


def working_tree_is_clean(root: Path | None = None) -> bool:
    return git("status", "--porcelain", cwd=root) == ""


class Reporter:
    """Collects failures so a check can report *all* problems, not just the first."""

    def __init__(self, title: str) -> None:
        self.title = title
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def finish(self) -> int:
        for message in self.warnings:
            print(f"  warn   {message}")
        for message in self.errors:
            print(f"  ERROR  {message}")
        if self.errors:
            print(f"\n{self.title}: {len(self.errors)} problem(s). See AGENTS.md.")
            return 1
        print(
            f"{self.title}: ok" + (f" ({len(self.warnings)} warning(s))" if self.warnings else "")
        )
        return 0
