#!/usr/bin/env python3
"""Scaffold an additional document under docs/.

The template ships with one paper; a monorepo earns its keep when there are
several (a conference paper, its journal extension, a thesis chapter) sharing
one bibliography.

    uv run python tools/new_paper.py paper-neurips26 --title "Some Title"
    uv run python tools/new_paper.py thesis --class report --title "..."

Creates the directory with `main.tex`, `acronyms.tex`, `.latexmkrc`,
`.overleaf.yml`, `AGENTS.md` and a materialized `references.bib`, then tells you
what to do next. It never touches an existing directory.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import repo_root, root_bib

LATEXMKRC = """\
# latexmk configuration for this document. Everything is set explicitly so a
# global ~/.latexmkrc cannot change what this project builds.
#
# No `ensure_path('BIBINPUTS', ...)`: this directory is pushed to Overleaf as a
# subtree root and cannot reach the monorepo root. `references.bib` sits beside
# main.tex as a generated copy.
$out_dir = 'build';
$pdf_mode = 1;
$pdflatex = 'pdflatex -interaction=nonstopmode -file-line-error %O %S';
$bibtex_use = 2;
@default_files = ('main.tex');
"""

OVERLEAF_YML = """\
# Overleaf sync configuration. See AGENTS.md, "Overleaf sync".
#
#   1. gh repo create <you>/<repo> --private
#   2. set `satellite` below to its SSH URL
#   3. make sync-paper PAPER={slug}
#   4. in Overleaf: Menu -> GitHub -> link that repository
#
# Leave `satellite` empty to disable syncing for this document.

satellite: ""
branch: main
"""

ACRONYMS = """\
% Acronym definitions for this document. Define them here, never inline.
% See the root AGENTS.md, "Acronyms", for the full policy.

% \\newacronym{rl}{RL}{reinforcement learning}
"""

AGENTS = """\
# Agent instructions — {title}

Document-specific conventions. Everything general is in the repository root
`AGENTS.md` — read that first. Keep this file to what varies per document.

## Venue and format

- **Venue:** *(fill in)*
- **Paper type:** *(fill in)*
- **Format:** `{cls}`
- **Submission:** *(fill in)*

## Important dates

| Milestone | Date |
|-----------|------|
| Paper submission | *(fill in)* |
| Notification | *(fill in)* |
| Camera-ready | *(fill in)* |

## Submission rules

- Original, unpublished work not under review elsewhere.
- Figures, tables and body text count toward the page limit.
- Verify every BibTeX entry before adding it to the **root** `references.bib`.

## Building

```bash
make paper PAPER={slug}
make wordcount PAPER={slug}
make arxiv PAPER={slug}
```

Figure PDFs and `references.bib` here are **generated**. See the root
`AGENTS.md`, "The generated-file contract".
"""

PREAMBLE_IEEE = r"""\documentclass[conference]{IEEEtran}"""
PREAMBLE_ARTICLE = r"""\documentclass[11pt,a4paper]{article}
\usepackage[margin=1in]{geometry}"""
PREAMBLE_REPORT = r"""\documentclass[11pt,a4paper]{report}
\usepackage[margin=1in]{geometry}"""

CLASSES = {
    "IEEEtran": (PREAMBLE_IEEE, "IEEEtran"),
    "article": (PREAMBLE_ARTICLE, "plain"),
    "report": (PREAMBLE_REPORT, "plain"),
}

MAIN_TEX = r"""%% ===========================================================================
%% {title}
%%
%% This document is compiled from the monorepo (`make paper PAPER={slug}`) and
%% pushed to Overleaf as a standalone git subtree. Every path here must stay
%% inside this directory: on Overleaf, this directory IS the project root.
%% `references.bib` and `figures/*.pdf` are generated copies committed for that
%% reason. See ../../AGENTS.md.
%% ===========================================================================
{documentclass}

\usepackage[T1]{{fontenc}}
\usepackage[utf8]{{inputenc}}
\usepackage{{microtype}}
\usepackage{{amsmath}}
\usepackage{{amssymb}}
\usepackage{{graphicx}}
\usepackage[table]{{xcolor}}
\usepackage{{booktabs}}
\usepackage{{enumitem}}

\graphicspath{{{{figures/}}{{./}}}}

%% Load order is load-bearing — see ../../AGENTS.md, "Acronyms".
\usepackage[acronym,nopostdot,nonumberlist]{{glossaries-extra}}
\makenoidxglossaries
\RestoreAcronyms
\setacronymstyle{{long-short}}
\input{{acronyms}}

\usepackage[hidelinks]{{hyperref}}
\usepackage{{cleveref}}

\begin{{document}}

\title{{{title}}}
{author_block}
\maketitle

\begin{{abstract}}
% NOTE: write the abstract last.
\end{{abstract}}

\section{{Introduction}}
\label{{sec:introduction}}

% NOTE: state the problem, the gap, and the contributions.

%% Uncomment once this document cites at least one entry. BibTeX emits an empty
%% `thebibliography` environment when nothing is cited, which is a LaTeX error.
%% Add entries to the ROOT references.bib, then run `make sync-bib`.
% \bibliographystyle{{{bibstyle}}}
% \bibliography{{references}}

\end{{document}}
"""

AUTHOR_IEEE = r"""
\author{\IEEEauthorblockN{Author Name}
\IEEEauthorblockA{Institution\\
Email: author@example.org}}
"""

AUTHOR_PLAIN = r"""
\author{Author Name\\Institution\\\texttt{author@example.org}}
\date{\today}
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("slug", help="directory name under docs/, e.g. paper-neurips26")
    parser.add_argument("--title", default=None, help="document title")
    parser.add_argument(
        "--class",
        dest="cls",
        default="IEEEtran",
        choices=sorted(CLASSES),
        help="LaTeX document class (default: IEEEtran)",
    )
    args = parser.parse_args(argv)

    root = repo_root()
    target = root / "docs" / args.slug
    if target.exists():
        raise SystemExit(f"error: docs/{args.slug} already exists")

    title = args.title or args.slug.replace("-", " ").title()
    documentclass, bibstyle = CLASSES[args.cls]
    author_block = AUTHOR_IEEE if args.cls == "IEEEtran" else AUTHOR_PLAIN

    (target / "figures").mkdir(parents=True)

    (target / "main.tex").write_text(
        MAIN_TEX.format(
            title=title,
            slug=args.slug,
            documentclass=documentclass,
            bibstyle=bibstyle,
            author_block=author_block,
        )
    )
    (target / "acronyms.tex").write_text(ACRONYMS)
    (target / ".latexmkrc").write_text(LATEXMKRC)
    (target / ".overleaf.yml").write_text(OVERLEAF_YML.format(slug=args.slug))
    (target / "AGENTS.md").write_text(AGENTS.format(title=title, slug=args.slug, cls=args.cls))
    (target / "references.bib").write_bytes(root_bib(root).read_bytes())
    (target / "figures" / ".gitkeep").write_text("")

    print(f"created docs/{args.slug}/")
    print("\nnext:")
    print(f"  make paper PAPER={args.slug}")
    print(f"  edit docs/{args.slug}/AGENTS.md   (venue, dates, page limit)")
    print(f"  edit docs/{args.slug}/.overleaf.yml to enable Overleaf sync")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
