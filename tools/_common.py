"""Shared helpers for the repo-level tooling in `tools/`.

These scripts run with the repo's uv environment (`uv run python tools/...`)
but deliberately keep their imports minimal so that `check_generated.py` can
run as a pre-commit hook without a heavy dependency tree.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

# Basenames of schematic PDFs included from LaTeX (`foo.drawio.pdf`).
_DRAWIO_PDF_NAME = re.compile(r"[\w.-]+\.drawio\.pdf")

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


def drawio_pdf_sources(root: Path | None = None) -> dict[str, Path]:
    """`figures/*.drawio.pdf` at the repo root, keyed by basename."""
    root = root or repo_root()
    figures = root / "figures"
    if not figures.is_dir():
        return {}
    return {p.name: p for p in sorted(figures.glob("*.drawio.pdf"))}


def paper_drawio_pdf_names(paper: Path) -> set[str]:
    """Schematic PDFs this document uses: existing copies plus TeX includes."""
    names: set[str] = set()
    figures_dir = paper / "figures"
    if figures_dir.is_dir():
        names.update(p.name for p in figures_dir.glob("*.drawio.pdf"))
    for tex in paper.glob("*.tex"):
        names.update(_DRAWIO_PDF_NAME.findall(tex.read_text(encoding="utf-8", errors="replace")))
    return names


TEMPLATE_CONFIG = ".template.yml"


def _yaml():
    try:
        import yaml
    except ModuleNotFoundError:  # pragma: no cover - depends on environment
        raise SystemExit(
            "error: pyyaml is not installed. Run `uv sync` and invoke these scripts "
            "with `uv run python tools/...`."
        ) from None
    return yaml


def templates_dir(root: Path | None = None) -> Path:
    return (root or repo_root()) / "tools" / "templates"


def list_templates(root: Path | None = None) -> list[str]:
    """Template names, i.e. directories under tools/templates/ with a main.tex."""
    return sorted(p.parent.name for p in templates_dir(root).glob("*/main.tex"))


def read_template(name: str, root: Path | None = None) -> dict:
    """Load tools/templates/<name>/template.yml, with the resolved asset paths."""
    root = root or repo_root()
    directory = templates_dir(root) / name
    if not (directory / "main.tex").is_file():
        available = ", ".join(list_templates(root)) or "(none)"
        raise SystemExit(f"error: no template named '{name}'. Available: {available}")

    config_path = directory / "template.yml"
    config = {}
    if config_path.is_file():
        config = _yaml().safe_load(config_path.read_text()) or {}

    config["name"] = name
    config["dir"] = directory
    config["main_tex"] = directory / "main.tex"
    # Assets are written relative to tools/templates/ so that templates can share
    # files (researchcommon.sty, orcid.pdf) instead of duplicating them.
    config["asset_paths"] = [templates_dir(root) / a for a in config.get("assets", [])]
    return config


def read_document_template(paper: Path) -> dict:
    """Which template a document uses, and the hash of its pristine main.tex."""
    path = paper / TEMPLATE_CONFIG
    if not path.is_file():
        return {}
    return _yaml().safe_load(path.read_text()) or {}


def write_document_template(paper: Path, name: str, main_tex_sha256: str) -> None:
    path = paper / TEMPLATE_CONFIG
    path.write_text(
        "# Generated by tools/set_template.py — do not edit.\n"
        "#\n"
        "# `main_tex_sha256` is the hash of main.tex as this template generated it.\n"
        "# `make set-template` compares against it and refuses to overwrite local\n"
        "# edits unless you pass FORCE=1.\n"
        f"template: {name}\n"
        f"main_tex_sha256: {main_tex_sha256}\n"
    )


def read_yaml(path: Path) -> dict:
    """Parse a YAML mapping, tolerating an empty or absent file."""
    if not path.is_file():
        return {}
    return _yaml().safe_load(path.read_text()) or {}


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


def ensure_remote(name: str, url: str, root: Path | None = None) -> None:
    """Create the named git remote, or point an existing one at `url`.

    Shared by every sync path in this directory: the Overleaf satellite, the
    upstream template and the vendored subtrees each address their counterpart
    through a remote named after it, so the URL lives in one tracked config file
    rather than in the shell history of whoever last ran the command.
    """
    root = root or repo_root()
    if name not in git("remote", cwd=root).splitlines():
        git("remote", "add", name, url, cwd=root)
        print(f"added git remote '{name}' -> {url}")
        return
    current = git("remote", "get-url", name, cwd=root)
    if current != url:
        git("remote", "set-url", name, url, cwd=root)
        print(f"updated git remote '{name}': {current} -> {url}")


def require_clean_tree(root: Path, action: str) -> None:
    """Refuse to run a sync against a dirty working tree.

    Every sync command here moves *committed* history, so an unclean tree means
    the thing you are looking at is not the thing that would move.
    """
    if not working_tree_is_clean(root):
        raise SystemExit(
            f"error: working tree is dirty. {action} moves committed history only, so "
            f"an unclean tree means the result would not match what you are looking at. "
            f"Commit or stash first."
        )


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
