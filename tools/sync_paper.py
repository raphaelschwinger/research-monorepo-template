#!/usr/bin/env python3
"""Materialize generated files into a paper directory, and sync it with Overleaf.

# Topology

    monorepo docs/<paper>/   <--git subtree-->   satellite GitHub repo
                                                        ^
                                                        | Overleaf's GitHub
                                                        v  integration
                                                 Overleaf project

Overleaf syncs a whole repository, so it cannot point at a subdirectory of this
monorepo. The satellite repo is the adapter: `git subtree` maps
`docs/<paper>/` onto its root, which is exactly the layout Overleaf expects
(`main.tex` and `references.bib` at the top level).

# Commands

    sync_paper.py materialize --paper paper-example   # copy bib, styles, schematic PDFs
    sync_paper.py push        --paper paper-example   # materialize + subtree push
    sync_paper.py pull        --paper paper-example   # subtree pull + absorb bib entries

`materialize` is what `make sync-bib` and `make paper` run; it is safe and offline.

# Before pushing

Overleaf's GitHub integration creates dated branches (`overleaf-2026-06-25-1209`)
on the *satellite*. Merge those into the satellite's `main` on GitHub first,
then run `pull` here. Pushing on top of un-merged Overleaf branches is how you
lose a coauthor's afternoon.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import (
    drawio_pdf_sources,
    ensure_remote,
    git,
    paper_drawio_pdf_names,
    read_document_template,
    read_template,
    read_yaml,
    rel,
    repo_root,
    require_clean_tree,
    root_bib,
)

OVERLEAF_CONFIG = ".overleaf.yml"


def resolve_paper(name: str, root: Path) -> Path:
    paper = root / "docs" / name
    if not (paper / "main.tex").is_file():
        raise SystemExit(
            f"error: docs/{name}/main.tex not found — is that the right document name?"
        )
    return paper


def read_overleaf_config(paper: Path) -> dict:
    path = paper / OVERLEAF_CONFIG
    if not path.is_file():
        raise SystemExit(
            f"error: {rel(path)} not found.\n"
            f"Create it with:\n\n"
            f"  satellite: git@github.com:<you>/<repo>.git\n"
            f"  branch: main\n\n"
            f"then link that repo to your Overleaf project via Overleaf's GitHub "
            f"integration. See AGENTS.md, 'Overleaf sync'."
        )
    config = read_yaml(path)
    if not config.get("satellite"):
        raise SystemExit(f"error: {rel(path)} has no `satellite:` remote URL")
    config.setdefault("branch", "main")
    return config


def _copy_if_changed(source: Path, target: Path, root: Path, changed: list[str]) -> None:
    if not target.is_file() or target.read_bytes() != source.read_bytes():
        shutil.copyfile(source, target)
        changed.append(rel(target, root))


def _materialize_drawio_figures(paper: Path, root: Path, changed: list[str]) -> None:
    """Copy root `figures/*.drawio.pdf` into this document's figures/ directory.

    Overleaf cannot see the repo-root `figures/` tree, so each document keeps a
    generated copy of every schematic it includes. A paper opts in by already
    having the copy, or by referencing the basename from a `.tex` file.
    """
    sources = drawio_pdf_sources(root)
    wanted = paper_drawio_pdf_names(paper)
    if not wanted:
        return

    dest_dir = paper / "figures"
    dest_dir.mkdir(parents=True, exist_ok=True)
    for name in sorted(wanted):
        source = sources.get(name)
        if source is None:
            continue
        _copy_if_changed(source, dest_dir / name, root, changed)


def materialize(paper: Path, root: Path) -> list[str]:
    """Copy the sources of truth into the paper directory. Returns changed files.

    Three kinds of generated file land here, for the same reason: Overleaf
    compiles the document directory in isolation, so anything the compiler needs
    must sit beside main.tex.

      * `references.bib` — a verbatim copy of the root bibliography.
      * template assets — `researchcommon.sty`, and a vendored `arxiv*.sty` or
        `orcid.pdf` when the document's template calls for them.
      * schematic PDFs — copies of `figures/*.drawio.pdf` that this document
        includes (or already has under `figures/`).
    """
    changed: list[str] = []

    _copy_if_changed(root_bib(root), paper / "references.bib", root, changed)

    document = read_document_template(paper)
    if document.get("template"):
        template = read_template(document["template"], root)
        for source in template["asset_paths"]:
            if not source.is_file():
                raise SystemExit(
                    f"error: template '{template['name']}' lists asset {rel(source, root)}, "
                    f"which does not exist"
                )
            _copy_if_changed(source, paper / source.name, root, changed)

    _materialize_drawio_figures(paper, root, changed)

    return changed


def remote_name(paper: Path) -> str:
    return f"overleaf-{paper.name}"


def link_ref(paper: Path) -> str:
    return f"refs/subtree/{paper.name}"


def ensure_history_link(paper: Path, prefix: str, root: Path) -> None:
    """Give the monorepo and the satellite a common ancestor. Runs once per paper.

    `git subtree split` synthesises a history in which the paper directory is
    the repository root — that is what the satellite (and therefore Overleaf)
    sees. Those synthetic commits share no ancestry with the monorepo, so a
    later `git subtree pull` reports "refusing to merge unrelated histories",
    and forcing it turns every single file into an add/add conflict.

    `git subtree add` avoids this by recording the split commit as a parent of
    your history. We cannot use `subtree add` — the document directory already
    exists, shipped with the template — so we do the same thing by hand: an
    `ours` merge that changes no files and exists purely to establish the merge
    base. From then on, pulls are ordinary three-way merges.
    """
    if git("rev-parse", "-q", "--verify", link_ref(paper), cwd=root, check=False):
        return

    print("first push for this document — linking subtree history ...")
    mainline = git("rev-parse", "HEAD", cwd=root)
    split = git("subtree", "split", f"--prefix={prefix}", cwd=root)
    if not split:
        raise SystemExit(f"error: `git subtree split --prefix={prefix}` produced no commit")

    git("merge", "-s", "ours", "--no-commit", "--allow-unrelated-histories", split, cwd=root)

    # The trailers are the whole point. `git subtree` finds previously-split
    # commits by reading `git-subtree-*:` footers out of commit messages; a
    # merge without them is invisible to it, and every later `git subtree
    # push` is then rejected as a non-fast-forward. This message is exactly
    # what `git subtree add` writes, so from git's perspective this directory
    # was added as a subtree all along.
    message = (
        f"Add '{prefix}/' from commit '{split}'\n"
        f"\n"
        f"git-subtree-dir: {prefix}\n"
        f"git-subtree-mainline: {mainline}\n"
        f"git-subtree-split: {split}\n"
    )
    git("commit", "--no-verify", "-m", message, cwd=root)
    git("update-ref", link_ref(paper), split, cwd=root)
    print(f"  linked at {split[:12]}")


def cmd_materialize(args, root: Path) -> int:
    """Copy bib, styles, and schematic PDFs into each document directory."""
    from _common import paper_dirs

    papers = [resolve_paper(args.paper, root)] if args.paper else paper_dirs(root)
    if not papers:
        print("materialize: no documents under docs/ — nothing to do")
        return 0

    any_changed = False
    for paper in papers:
        for path in materialize(paper, root):
            print(f"materialized {path}")
            any_changed = True
    if not any_changed:
        print("materialize: generated files already current")
    return 0


def cmd_push(args, root: Path) -> int:
    """Materialize, verify, then git subtree push to the Overleaf satellite."""
    paper = resolve_paper(args.paper, root)
    config = read_overleaf_config(paper)

    changed = materialize(paper, root)
    if changed:
        raise SystemExit(
            "error: generated files were out of date and have been refreshed:\n  "
            + "\n  ".join(changed)
            + "\n\nReview and commit them, then run the push again."
        )

    require_clean_tree(root, "`git subtree push`")

    prefix = rel(paper, root)
    remote = remote_name(paper)
    ensure_remote(remote, config["satellite"], root)

    # Establish the shared ancestor before the first split, so the satellite's
    # history and ours are relatable from the very first push.
    ensure_history_link(paper, prefix, root)

    print(f"pushing {prefix} -> {config['satellite']} ({config['branch']})")

    # `split --rejoin` rather than `git subtree push`. Plain `subtree push`
    # splits without recording the result, so the *next* pull recomputes a
    # different split, picks a wrong merge base, and reports conflicts on
    # edits that do not overlap at all — reliably, from the second sync cycle
    # onwards. `--rejoin` writes the split back into our history as a marker
    # commit, which keeps every later split incremental and correct.
    output = git("subtree", "split", f"--prefix={prefix}", "--rejoin", cwd=root)
    split = output.splitlines()[-1].strip() if output else ""
    if not split:
        raise SystemExit(f"error: `git subtree split --prefix={prefix}` produced no commit")

    git("push", remote, f"{split}:refs/heads/{config['branch']}", cwd=root)

    print("\ndone. Overleaf will pick the change up on its next pull from GitHub.")
    return 0


def cmd_pull(args, root: Path) -> int:
    """git subtree pull from the satellite, then absorb any new bib entries."""
    paper = resolve_paper(args.paper, root)
    config = read_overleaf_config(paper)

    require_clean_tree(root, "`git subtree pull`")

    prefix = rel(paper, root)
    remote = remote_name(paper)
    ensure_remote(remote, config["satellite"], root)

    if not git("rev-parse", "-q", "--verify", link_ref(paper), cwd=root, check=False):
        raise SystemExit(
            f"error: {prefix} has never been pushed to its satellite, so there is no\n"
            f"common ancestor to merge against. Run `make sync-paper PAPER={paper.name}` "
            f"first."
        )

    print(f"pulling {config['satellite']} ({config['branch']}) -> {prefix}")

    # Deliberately NOT `--squash`: squashing discards the ancestry that lets the
    # next `git subtree push` fast-forward, and it refuses outright without the
    # marker commit that `ensure_history_link` writes.
    result = git(
        "subtree",
        "pull",
        f"--prefix={prefix}",
        remote,
        config["branch"],
        "-m",
        f"Merge Overleaf changes into {prefix}",
        cwd=root,
        check=False,
    )
    print(result)
    if git("ls-files", "--unmerged", cwd=root):
        raise SystemExit(
            "\nMerge conflicts need a human. Resolve them, `git add` the files and\n"
            f"`git commit`, then run `make bib-absorb PAPER={paper.name}` and "
            f"`make sync-bib`."
        )

    print("\nreconciling the bibliography...")
    import bib_absorb

    status = bib_absorb.main(["--paper", paper.name])
    if status != 0:
        print(
            "\nBibliography conflicts need a human. The subtree pull itself "
            "succeeded and is committed."
        )
        return status

    changed = materialize(paper, root)
    if changed:
        print("\nregenerated:")
        for path in changed:
            print(f"  {path}")
        print("Commit these together with the pull.")

    print(
        "\nNext: `make figures` if a coauthor touched anything a figure depends on, "
        "then `make check-generated`."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name, handler, paper_required in (
        ("materialize", cmd_materialize, False),
        ("push", cmd_push, True),
        ("pull", cmd_pull, True),
    ):
        summary = ((handler.__doc__ or "").strip().splitlines() or [name])[0]
        sp = sub.add_parser(name, help=summary)
        sp.add_argument(
            "--paper",
            required=paper_required,
            help="document directory name under docs/"
            + ("" if paper_required else " (default: all)"),
        )
        sp.set_defaults(handler=handler)

    args = parser.parse_args(argv)
    return args.handler(args, repo_root())


if __name__ == "__main__":
    raise SystemExit(main())
