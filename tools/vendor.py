#!/usr/bin/env python3
"""Vendor upstream ML templates into code/vendor/ as git subtrees, both ways.

# Topology

    monorepo code/vendor/<name>/   <--git subtree-->   upstream repository

A subtree keeps upstream's files in this tree — so they resolve as ordinary
imports and join the uv workspace — while remaining a real, mergeable history.
That is what lets a fix travel back out again instead of dying in a fork.

# Why no --squash

`--squash` collapses upstream history into a single opaque commit. It reads as
tidier, and it forecloses `push`: the ancestry that lets `git subtree split`
produce a patch series is exactly what the squash threw away. `sync_paper.py`
avoids it for the Overleaf satellite for the same reason.

# The registry

`code/vendor/vendors.yml` records the URL and branch per vendored tree, so
`update` and `push` need only a name. It sits beside the subtree directories,
never inside one, so it is not part of any prefix and never travels upstream.

# Commands

    vendor.py add    --name lightning-hydra --url https://github.com/... [--ref main]
    vendor.py update --name lightning-hydra
    vendor.py push   --name lightning-hydra --branch fix-x
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import (
    ensure_remote,
    git,
    read_yaml,
    repo_root,
    require_clean_tree,
)

VENDOR_DIR = "code/vendor"
REGISTRY = "vendors.yml"


def registry_path(root: Path) -> Path:
    return root / VENDOR_DIR / REGISTRY


def read_registry(root: Path) -> dict:
    return read_yaml(registry_path(root))


def write_registry(root: Path, entries: dict) -> None:
    lines = [
        "# Vendored upstream subtrees under code/vendor/.",
        "#",
        "# Written by tools/vendor.py. Recording the URL here rather than retyping it",
        "# means `make vendor-update` and `make vendor-push` need only NAME=, and that",
        "# a fresh clone knows where each vendored tree came from.",
        "",
    ]
    for name in sorted(entries):
        entry = entries[name]
        lines.append(f"{name}:")
        lines.append(f"  url: {entry['url']}")
        lines.append(f"  ref: {entry.get('ref', 'main')}")
    registry_path(root).write_text("\n".join(lines) + "\n")


def resolve(name: str, root: Path) -> dict:
    entries = read_registry(root)
    if name not in entries:
        known = ", ".join(sorted(entries)) or "(none vendored yet)"
        raise SystemExit(
            f"error: no vendored tree named '{name}' in {VENDOR_DIR}/{REGISTRY}.\n"
            f"Known: {known}\n"
            f"Vendor one with:  make vendor-add NAME=<name> URL=<git-url>"
        )
    entry = entries[name]
    entry.setdefault("ref", "main")
    return entry


def prefix_for(name: str) -> str:
    return f"{VENDOR_DIR}/{name}"


def remote_name(name: str) -> str:
    return f"vendor-{name}"


def cmd_add(args, root: Path) -> int:
    """Vendor an upstream repository as a new subtree under code/vendor/."""
    entries = read_registry(root)
    if args.name in entries:
        raise SystemExit(
            f"error: '{args.name}' is already vendored. To refresh it:\n"
            f"    make vendor-update NAME={args.name}"
        )

    require_clean_tree(root, "`git subtree add`")
    prefix = prefix_for(args.name)
    if (root / prefix).exists():
        raise SystemExit(f"error: {prefix} already exists; pick another NAME or remove it first")

    ensure_remote(remote_name(args.name), args.url, root)

    # No --squash: see the module docstring. This is the one irreversible choice
    # here — a tree vendored with --squash cannot later be pushed back without
    # rewriting history.
    print(f"vendoring {args.url} ({args.ref}) -> {prefix}")
    git("subtree", "add", f"--prefix={prefix}", args.url, args.ref, cwd=root)

    entries[args.name] = {"url": args.url, "ref": args.ref}
    write_registry(root, entries)
    git("add", f"{VENDOR_DIR}/{REGISTRY}", cwd=root)
    git("commit", "--no-verify", "-m", f"Record vendored subtree {args.name}", cwd=root)

    # The new subtree is a uv workspace member the moment it lands, so the next
    # `uv run` anywhere in the repo rewrites uv.lock. Say so here: otherwise the
    # very next vendor command refuses with an unexplained "working tree is dirty".
    print(
        f"\nvendored into {prefix}; it is now a uv workspace member.\n"
        f"\n"
        f"Next, and before any other vendor command:\n"
        f"    uv sync\n"
        f"    git add uv.lock && git commit -m 'Lock {args.name} into the workspace'\n"
        f"\n"
        f"Refresh it later with:  make vendor-update NAME={args.name}"
    )
    return 0


def cmd_update(args, root: Path) -> int:
    """Pull upstream changes into an existing vendored subtree."""
    entry = resolve(args.name, root)
    require_clean_tree(root, "`git subtree pull`")

    prefix = prefix_for(args.name)
    remote = remote_name(args.name)
    ensure_remote(remote, entry["url"], root)
    ref = args.ref or entry["ref"]

    print(f"pulling {entry['url']} ({ref}) -> {prefix}")
    result = git(
        "subtree",
        "pull",
        f"--prefix={prefix}",
        remote,
        ref,
        "-m",
        f"Merge upstream changes into {prefix}",
        cwd=root,
        check=False,
    )
    print(result)

    if git("ls-files", "--unmerged", cwd=root):
        raise SystemExit(
            f"\nMerge conflicts need a human — {prefix} was changed on both sides.\n"
            f"Resolve them, `git add`, `git commit`, then consider which case this is:\n"
            f"\n"
            f"  * a fix of yours that is still an open PR upstream — normal, and it\n"
            f"    stops recurring once upstream merges it;\n"
            f"  * a project-specific edit, which is what the 'do not edit vendored\n"
            f"    trees' rule exists to prevent. Move it to code/src/research/, or it\n"
            f"    will conflict again on every single update."
        )

    print("\nNext: `uv sync` — upstream may have changed its dependencies.")
    return 0


def cmd_push(args, root: Path) -> int:
    """Publish commits made under code/vendor/<name>/ back to upstream."""
    entry = resolve(args.name, root)
    require_clean_tree(root, "`git subtree push`")

    prefix = prefix_for(args.name)
    remote = remote_name(args.name)
    url = args.url or entry["url"]
    ensure_remote(remote, url, root)

    print(f"splitting {prefix} -> {url} ({args.branch})")

    # `split --rejoin` rather than plain `git subtree push`: without the rejoin
    # marker the *next* split is recomputed from scratch, picks a different merge
    # base, and reports conflicts on edits that do not overlap. Same reasoning as
    # tools/sync_paper.py.
    output = git("subtree", "split", f"--prefix={prefix}", "--rejoin", cwd=root)
    split = output.splitlines()[-1].strip() if output else ""
    if not split:
        raise SystemExit(f"error: `git subtree split --prefix={prefix}` produced no commit")

    try:
        git("push", remote, f"{split}:refs/heads/{args.branch}", cwd=root)
    except SystemExit:
        # Much the most common outcome: it is someone else's repository and you
        # have no write access. The split commit is already built, so the fork
        # route is a one-line substitution rather than a restart.
        print(
            f"\nThe push was rejected — usually because you have no write access to\n"
            f"{url}, which is the normal case for someone else's template.\n"
            f"Push the same split to your own fork and open the PR from there:\n"
            f"    gh repo fork {url} --remote-name {remote}-fork --clone=false\n"
            f"    git push {remote}-fork {split}:refs/heads/{args.branch}\n"
            f"    gh pr create --repo {url} --head <your-gh-user>:{args.branch}\n"
        )
        return 1

    print(
        f"\npushed {split[:12]} -> {args.branch}.\n"
        f"Open the pull request with:\n"
        f"    gh pr create --repo {url} --head {args.branch}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help=(cmd_add.__doc__ or "").splitlines()[0])
    p_add.add_argument("--name", required=True, help="directory name under code/vendor/")
    p_add.add_argument("--url", required=True, help="upstream git URL")
    p_add.add_argument("--ref", default="main", help="upstream branch (default: main)")
    p_add.set_defaults(handler=cmd_add)

    p_update = sub.add_parser("update", help=(cmd_update.__doc__ or "").splitlines()[0])
    p_update.add_argument("--name", required=True, help="a name from code/vendor/vendors.yml")
    p_update.add_argument("--ref", help="override the recorded branch for this pull")
    p_update.set_defaults(handler=cmd_update)

    p_push = sub.add_parser("push", help=(cmd_push.__doc__ or "").splitlines()[0])
    p_push.add_argument("--name", required=True, help="a name from code/vendor/vendors.yml")
    p_push.add_argument("--branch", required=True, help="branch to create upstream")
    p_push.add_argument("--url", help="push somewhere other than the recorded URL (e.g. a fork)")
    p_push.set_defaults(handler=cmd_push)

    args = parser.parse_args(argv)
    return args.handler(args, repo_root())


if __name__ == "__main__":
    raise SystemExit(main())
