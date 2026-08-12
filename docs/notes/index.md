---
title: Background Notes
---

A MyST site for literature notes, derivations and reading summaries — the
material that informs the papers but does not belong in them.

It reads the root `references.bib` directly, so a note and a paper cite the same
entry by the same key. Cite with {cite:p}`mnih2015human`.

```bash
npm install -g mystmd    # once
make notes               # serve at localhost:3000
```

## Why this is separate from `docs/paper-*/`

Paper directories are pushed to Overleaf as git subtrees and must be
self-contained. This site is not, so it can reach up the tree to the root
bibliography and to `figures/`. That is the whole difference.

## Suggested structure

One file per topic. Keep them short and heavily cited; they are the raw material
a related-work section is written from, not prose to be pasted into a paper.
