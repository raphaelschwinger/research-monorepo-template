# Agent instructions — Example Paper

Document-specific conventions. Everything general (the generated-file contract,
figure rules, `% NOTE:` protocol, acronym policy, Overleaf sync) is in the
repository root `AGENTS.md` — read that first.

Keep this file to what actually varies per document: venue, deadlines, limits,
and submission rules.

## Venue and format

- **Venue:** *(fill in — conference/journal, edition, location)*
- **Paper type:** *(e.g. 8-page full paper, 4-page workshop paper)*
- **Format:** `IEEEtran`, `conference` mode. IEEEtran ships with TeX Live and
  Overleaf, so it is not vendored. **For camera-ready, vendor the exact
  `IEEEtran.cls` / `IEEEtran.bst` the venue requires into this directory** —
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

## Figures in this document

| Figure | Source | Rebuild with |
|---|---|---|
| `figures/learning_curve.pdf` | `code/studies/example/figures/fig_learning_curve.py` | `make plots` |

Figure PDFs and `references.bib` in this directory are **generated**. See the
root `AGENTS.md`, "The generated-file contract".
