# Agent instructions — Example Paper

Document-specific conventions. Everything general (the generated-file contract,
figure rules, `% NOTE:` protocol, acronym policy, Overleaf sync) is in the
repository root `AGENTS.md` — read that first.

Keep this file to what actually varies per document: venue, deadlines, limits,
and submission rules.

## Venue and format

- **Venue:** *(fill in — conference/journal, edition, location)*
- **Paper type:** *(e.g. 8-page full paper, 4-page workshop paper)*
- **Template:** `ieee-conference` — switch with
  `make set-template PAPER=paper-example TEMPLATE=<name>` (`make templates` lists
  them). **For camera-ready, vendor the exact `IEEEtran.cls` / `IEEEtran.bst` the
  venue requires** and add them to `assets:` in the template's `template.yml` —
  publishers check the version.
- **Submission:** *(EasyChair / OpenReview / other — link)*

## Important dates

| Milestone | Date |
|-----------|------|
| Abstract deadline | *(fill in)* |
| Paper submission | *(fill in)* |
| Notification | *(fill in)* |
| Camera-ready | *(fill in)* |

## Submission rules

- Original, unpublished work not under review elsewhere.
- Remove all template guidance/boilerplate before submission.
- Figures, tables and body text all count toward the page limit.
- Verify every BibTeX entry before adding it to the **root** `references.bib`.
  Never fabricate a citation.

## Building

```bash
make paper PAPER=paper-example     # -> docs/paper-example/build/main.pdf
make wordcount PAPER=paper-example
make arxiv PAPER=paper-example     # flat submission bundle with prebuilt .bbl
make diff PAPER=paper-example OLD=<git-ref>   # latexdiff against an earlier version
```

## Where things live

| File | Owner |
|---|---|
| `metadata.tex` | you — title, authors, affiliations, keywords |
| `abstract.tex` | you — abstract prose only |
| `text.tex` | you — every section |
| `acronyms.tex` | you — `\newacronym` definitions |
| `main.tex` | **generated** from the template; edit `tools/templates/<name>/main.tex` |
| `references.bib`, `*.sty`, `figures/*.pdf` | **generated** |

Cite with `\citep` / `\citet`, and put new prose-level macros in
`tools/templates/_shared/researchcommon.sty` — that is what lets this document
change template without touching the writing.

## Figures in this document

| Figure | Source | Rebuild with |
|---|---|---|
| `figures/learning_curve.pdf` | `code/studies/example/figures/fig_learning_curve.py` | `make plots` |

If you add a `figures/*.drawio` schematic, `make drawio` and `make paper` copy
its PDF into this directory for Overleaf — do not hand-copy it.

See the root `AGENTS.md`, "The generated-file contract".
