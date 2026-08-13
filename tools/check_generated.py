#!/usr/bin/env python3
"""Verify that every generated file in the repo is up to date.

This is what makes "single source of truth" enforceable rather than
aspirational. It is wired into pre-commit and into CI, and it checks:

1.  **Bibliography copies.** `docs/<paper>/references.bib` must be byte-identical
    to the root `references.bib`. The copy exists only because Overleaf compiles
    the paper subtree in isolation and cannot see the repo root.

2.  **Schematic copies.** `docs/<paper>/figures/*.drawio.pdf` must be
    byte-identical to the matching export under `figures/`. Same reason: the
    compiler never sees the repo-root figures tree.

3.  **Figure provenance.** Every figure PDF recorded in
    `docs/<paper>/figures/.provenance.json` must still match the inputs it was
    built from. Content hashes are used rather than mtimes, because a fresh
    `git clone` gives every file the same checkout time.

Exit status is 0 when everything is current, 1 otherwise.

    uv run python tools/check_generated.py
    uv run python tools/check_generated.py --paper paper-example
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import (
    Reporter,
    drawio_pdf_sources,
    paper_dirs,
    paper_drawio_pdf_names,
    read_document_template,
    read_provenance,
    read_template,
    rel,
    repo_root,
    root_bib,
    sha256_file,
)


def check_bib_copy(paper: Path, root: Path, report: Reporter) -> None:
    source = root_bib(root)
    copy = paper / "references.bib"

    if not copy.is_file():
        report.error(f"{rel(copy, root)} is missing. Run: make sync-bib")
        return

    if source.read_bytes() != copy.read_bytes():
        report.error(
            f"{rel(copy, root)} differs from the root references.bib.\n"
            f"         If you edited the copy directly, run `make bib-absorb PAPER={paper.name}` "
            f"to lift new entries into the root bib.\n"
            f"         Otherwise run `make sync-bib` to regenerate it."
        )


def check_template_assets(paper: Path, root: Path, report: Reporter) -> None:
    """Style files copied in from tools/templates/ must match their source.

    Same contract as the bibliography copy: the copies exist only because
    Overleaf compiles this directory standalone, so the source of truth is under
    tools/templates/ and the copy is regenerated, never hand-edited.
    """
    document = read_document_template(paper)
    name = document.get("template")

    if not name:
        report.warn(
            f"{rel(paper, root)} has no {rel(paper / '.template.yml', root)} — "
            f"its template is unknown, so style assets cannot be verified. "
            f"Run: make set-template PAPER={paper.name} TEMPLATE=<name>"
        )
        return

    template = read_template(name, root)

    for source in template["asset_paths"]:
        copy = paper / source.name

        if not source.is_file():
            report.error(
                f"template '{name}' lists asset {rel(source, root)}, which does not exist"
            )
            continue

        if not copy.is_file():
            report.error(f"{rel(copy, root)} is missing. Run: make sync-bib")
            continue

        if source.read_bytes() != copy.read_bytes():
            report.error(
                f"{rel(copy, root)} differs from {rel(source, root)}.\n"
                f"         That file is generated. Edit the source under "
                f"tools/templates/ instead, then run `make sync-bib`."
            )


def check_drawio_copies(paper: Path, root: Path, report: Reporter) -> None:
    """Document copies of `figures/*.drawio.pdf` must match the root exports."""
    sources = drawio_pdf_sources(root)
    for name in sorted(paper_drawio_pdf_names(paper)):
        dest = paper / "figures" / name
        source = sources.get(name)
        dest_rel = rel(dest, root)

        if source is None:
            report.error(
                f"{dest_rel} has no matching export at figures/{name}.\n"
                f"         Add the .drawio source under figures/ and run `make drawio`."
            )
            continue

        if not dest.is_file():
            report.error(f"{dest_rel} is missing. Run: make sync-bib")
            continue

        if dest.read_bytes() != source.read_bytes():
            report.error(
                f"{dest_rel} differs from figures/{name}.\n"
                f"         That file is a generated copy. Run `make drawio` (or `make paper`)."
            )


def check_figure_provenance(paper: Path, root: Path, report: Reporter) -> None:
    figures_dir = paper / "figures"
    provenance = read_provenance(figures_dir)

    if not provenance:
        # A paper with no data plots is fine; schematics are checked separately.
        return

    for figure_name, record in sorted(provenance.items()):
        figure_path = figures_dir / figure_name

        if not figure_path.is_file():
            report.error(
                f"{rel(figure_path, root)} is recorded in provenance but missing. Run: make plots"
            )
            continue

        for input_rel, recorded_hash in sorted(record.get("inputs", {}).items()):
            input_path = root / input_rel
            if not input_path.is_file():
                report.error(
                    f"{rel(figure_path, root)} was built from {input_rel}, which no longer exists."
                )
                continue
            actual_hash = sha256_file(input_path)
            if actual_hash != recorded_hash:
                script = record.get("script", "its figure script")
                report.error(
                    f"{rel(figure_path, root)} is STALE: {input_rel} changed since it was built.\n"
                    f"         Rebuild with `make plots` (script: {script})."
                )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--paper",
        help="only check this document directory name (default: all of docs/*/ with a main.tex)",
    )
    # pre-commit passes the staged filenames; we always check the whole repo,
    # so accept and ignore them rather than erroring out.
    parser.add_argument("files", nargs="*", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    root = repo_root()
    papers = paper_dirs(root)
    if args.paper:
        papers = [p for p in papers if p.name == args.paper]
        if not papers:
            raise SystemExit(f"error: no document directory named docs/{args.paper}")

    if not papers:
        print("check-generated: no documents found under docs/ — nothing to check")
        return 0

    report = Reporter("check-generated")
    for paper in papers:
        check_bib_copy(paper, root, report)
        check_template_assets(paper, root, report)
        check_drawio_copies(paper, root, report)
        check_figure_provenance(paper, root, report)
    return report.finish()


if __name__ == "__main__":
    raise SystemExit(main())
