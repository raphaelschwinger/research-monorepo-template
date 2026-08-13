# Agent instructions

Conventions for AI assistants working in this repository. The human-facing
handbook for the machinery is `docs/documentation/README.md` (it is the root
`README.md` until `bootstrap.sh` moves it there and puts a project README in its
place). Per-document specifics (venue, deadlines, page limits) live in
`docs/<document>/AGENTS.md`.

## What this repository is

A **research monorepo**: the papers and the code that produces their numbers
live in one tree, so that a figure in a paper has a traceable path back to the
script and the data that produced it.

```
references.bib          SINGLE SOURCE OF TRUTH for every document
docs/<document>/        one LaTeX document each; syncs to Overleaf as a subtree
docs/documentation/     the template handbook — kept verbatim, do not rewrite
docs/notes/             MyST site for background notes (reads the root bib directly)
figures/                hand-authored draw.io schematics, shared across documents
figures/tools/          the draw.io export + normalization pipeline
code/                   all experiment code
code/src/research/      the installable package
code/configs/           Hydra config tree
code/studies/<name>/    per-study results, figure scripts, slurm scripts
code/vendor/            upstream ML template(s), vendored via git subtree
tools/                  bib materialization, Overleaf sync, staleness checks
tools/templates/        LaTeX document templates
data/                   datasets, checkpoints, downloads — gitignored
.devcontainer/          CUDA + uv dev container; base/ is a git submodule
.template-upstream.yml  the template this project was generated from
```

## The generated-file contract

This is the most important thing to understand before editing anything.

| File | Status | Edit it? |
|---|---|---|
| `references.bib` (root) | **source of truth** | yes — the only bib a human edits |
| `docs/*/references.bib` | generated copy | **no** — regenerate with `make sync-bib` |
| `docs/*/main.tex` | generated from a template | **no** — edit `tools/templates/<name>/main.tex` |
| `docs/*/{metadata,abstract,text,acronyms}.tex` | **source** | yes — this is the writing |
| `docs/*/*.sty`, `docs/*/orcid.pdf` | generated copy | **no** — edit `tools/templates/` |
| `docs/*/.template.yml` | generated | **no** — written by `make set-template` |
| `docs/*/figures/*.pdf` (data plots) | generated | **no** — regenerate with `make plots` |
| `docs/*/figures/*.drawio.pdf` | generated copy | **no** — `make drawio` copies from `figures/` |
| `docs/*/figures/.provenance.json` | generated | **no** — written by `save_figure` |
| `code/studies/*/results/*.parquet` | generated, **committed** | no — regenerate with `make results` |
| `figures/*.drawio` | source | yes |
| `figures/*.drawio.{svg,png,pdf}` | generated, **committed** | no — regenerate with `make drawio` |
| `docs/documentation/README.md` | upstream, **committed** | no — it merges from the template |
| `code/vendor/<name>/**` | upstream, **committed** | no — see "Upstreams" |
| `code/vendor/vendors.yml` | registry | **no** — written by `make vendor-add` |
| `.template-upstream.yml` | **source** | yes — the one place the template URL lives |

The copies exist because Overleaf compiles `docs/<document>/` in isolation: it
cannot see the repository root and cannot run shell commands. Everything the
compiler needs must sit beside `main.tex`.

`make check-generated` fails if any generated file has drifted from its source.
It runs in pre-commit and in CI. **If it fails, regenerate — do not hand-edit
the generated file to match.**

## Everyday commands

```bash
make              # list all targets
make setup        # uv sync (add --extra ml for torch)
make all          # results -> figures -> paper
make results      # run the study, write aggregated results
make plots        # results -> docs/*/figures/*.pdf
make paper        # compile the paper
make check        # everything CI checks: lint, tests, generated files, figures
```

`PAPER=` selects the document (defaults to the first one under `docs/`);
`STUDY=` selects the study.

## Figures

There are two kinds, and they never mix:

- **Schematics** — hand-authored `figures/*.drawio` at the repo root, exported
  by `make drawio`. Architecture diagrams, conceptual figures. The PDF export
  is copied into any `docs/<document>/figures/` that includes it, because
  Overleaf cannot see the repo-root `figures/` tree. `make paper` refreshes
  those copies before compiling.
- **Data plots** — `code/studies/<study>/figures/*.py`, rendered by `make plots`.

Every data plot **must** go through `research.plotting.save_figure` and declare
its `inputs=`. That is what records provenance and lets `make check-generated`
detect staleness. A figure script that reads from `logs/` instead of from
committed results is a bug: it will not rebuild on another machine.

Figure scripts read **only** committed, aggregated results. They never trigger
training and never need a GPU.

### draw.io authoring rules

Canonical style keys are in `figures/tools/drawio_styles.py` (dict `S`). Import
from it rather than inventing colours.

1. **Hand-drawn look:** `sketch=1;curveFitting=1;jiggle=2` on every shape and edge.
2. **Typography:** `fontFamily=Helvetica`, `fontSize=14` minimum on every label.
3. **Fills:** white or transparent interiors; never an opaque full-page background rectangle.
4. **Strokes:** default black; accents `#6c8ebf` `#82b366` `#d79b00` `#b85450` `#9673a6` as *stroke only*.
5. **No `light-dark()` in exports** — the normalization script strips these.

Always commit both the `.drawio` source and its exports. Verify with
`make check-figures`. Never reference a `.drawio` file from LaTeX; use the
`.pdf` or `.png` export.

## LaTeX conventions

- Build with `make paper`. It runs `latexmk -norc -r .latexmkrc`, which is
  deliberate: a global `~/.latexmkrc` must not silently participate in the build.
- Never commit `build/` or any LaTeX intermediate.
- Figure and bib paths in `main.tex` are relative to the document directory and
  **must never reach outside it** (`../../figures/...` breaks Overleaf).

### Templates and where the writing lives

`main.tex` is **generated**. A document's prose lives in four files that no
template switch ever touches:

| File | Holds |
|---|---|
| `metadata.tex` | title, short title, authors, affiliations, emails, ORCIDs, keywords |
| `abstract.tex` | the abstract, prose only — the template supplies `\begin{abstract}` |
| `text.tex` | every `\section` |
| `acronyms.tex` | `\newacronym` definitions |

```bash
make templates                                      # list what is available
make set-template PAPER=<doc> TEMPLATE=<name>       # switch
```

Templates live in `tools/templates/`: `ieee-conference`, `ieee-journal`,
`arxiv-kourgeorge` (upstream), `arxiv-custom` (ours, editable).

**When asked to change the preamble, change the template source**
(`tools/templates/<name>/main.tex`), not a document's `main.tex`. A document's
copy is regenerated and its hash is recorded; editing it makes the next
`make set-template` refuse until forced.

Two rules keep prose portable across templates — if you break either, `text.tex`
is welded to one format again:

- **Cite with `\citep` / `\citet`.** Every template loads `natbib`; the IEEE
  templates use `IEEEtranN.bst` for exactly this reason (stock `IEEEtran.bst`
  renders `\citet` as `(author?)`).
- **Prose-level macros go in `tools/templates/_shared/researchcommon.sty`**,
  which every template loads — never in a single template's preamble. That is
  where the `contributions` environment lives.

Author blocks are per template (`\IEEEauthorblockN` vs `authblk`), so adding an
author means editing `metadata.tex` **and** one line of the template's
`main.tex`. This is deliberate; do not try to generate it.

### Author notes (`% NOTE:` comments)

`% NOTE: ...` comments in `docs/**/*.tex` are author instructions for prose that
is planned but not yet written.

- **Never remove, rewrite or override them** when editing nearby text.
- When drafting a section, treat the nearest `% NOTE:` as the specification for
  what belongs there.
- Remove one only after the described content is fully written **and** the user
  asks for cleanup.

### Acronyms

Managed with `glossaries-extra`.

- **Definitions:** `docs/<document>/acronyms.tex` — add `\newacronym{key}{SHORT}{long form}`
  there, never inline in the body. Use `plural=` / `shortplural=` when the first
  occurrence is `\glspl{key}`.
- **In prose:** `\gls{key}` / `\glspl{key}` mid-sentence; `\Gls{key}` / `\Glspl{key}` at sentence start.
- **Do not glossarify** proper names (DINOv2, PyTorch, NAVSIM) or affiliations.
- **Preamble order is load-bearing:** `glossaries-extra`, then `\makenoidxglossaries`,
  `\RestoreAcronyms`, `\setacronymstyle{long-short}`, then `\input{acronyms}` —
  all **before** `hyperref`.
- **Moving arguments:** in section titles wrap as `\texorpdfstring{\gls{key}}{SHORT}`.
- `\makenoidxglossaries` means no external `makeglossaries` step; plain latexmk suffices.

### Bibliography

- Add entries to the **root** `references.bib` only, then `make sync-bib`.
- **Never fabricate a citation.** Verify every entry against DOI, DBLP or the
  publisher page before adding it. Prefer DBLP exports.
- Keys are `authorYEARkeyword`, e.g. `mnih2015human`.

## Overleaf sync

```
monorepo docs/<doc>/  <--git subtree-->  satellite GitHub repo  <--> Overleaf project
```

Overleaf syncs a whole repository and cannot point at a subdirectory, so a small
satellite repo per paper is the adapter. Configure it in `docs/<doc>/.overleaf.yml`.

```bash
make sync-paper PAPER=<doc>    # push: materialize, verify, subtree push
make pull-paper PAPER=<doc>    # pull: subtree pull, then absorb new bib entries
```

**Before pulling:** Overleaf's GitHub integration pushes dated branches
(`overleaf-2026-06-25-1209`) to the *satellite*. Merge those into the
satellite's `main` on GitHub first.

**Two bookkeeping commits will appear in your history. Do not delete them.**
The first push writes an `Add 'docs/<doc>/' from commit ...` marker that gives
the monorepo and the satellite a common ancestor, and every push adds a
`git subtree split --rejoin` marker. Without them, `git subtree` recomputes a
different split each time, picks the wrong merge base, and reports conflicts on
edits that do not overlap — reliably, from the second sync cycle onwards. They
change no files.

**Conflict ownership.** Coauthors own `*.tex` prose. `references.bib` and
`figures/*.pdf` are generated and marked `merge=ours` in `.gitattributes`, so a
pull never corrupts them. Bib entries a coauthor added are recovered by
`tools/bib_absorb.py` (run automatically by `make pull-paper`), never by git's
merge machinery.

## Upstreams

Besides Overleaf, three things here come from another repository, and all three
are **two-way**. Human-facing detail is in `docs/documentation/README.md`,
"Staying in sync with upstreams".

| Upstream | In | Out | Config |
|---|---|---|---|
| the template this project was generated from | `make template-update` | `make template-contribute` | `.template-upstream.yml` |
| `code/vendor/<name>` | `make vendor-update NAME=` | `make vendor-push NAME=` | `code/vendor/vendors.yml` |
| `.devcontainer/base` | `make devcontainer-update` | `make devcontainer-contribute` | `.gitmodules` |

Rules that keep these paths working:

- **Never add `--squash` to a `git subtree` command.** It collapses the ancestry
  that `subtree split` needs, so it silently converts a two-way sync into a
  one-way copy. `tools/sync_paper.py` and `tools/vendor.py` both avoid it
  deliberately; the comments there say why.
- **A commit destined for an upstream must touch only that upstream's files.**
  `make vendor-push` splits by prefix and `make template-contribute` cherry-picks
  whole commits, so a commit that mixes a vendored fix with a change to
  `code/src/research/` cannot be sent anywhere. Split it first.
- **`refs/template/base` and the `Link template history at …` commit are
  bookkeeping. Do not delete them** — they are the merge base that makes
  `template-update` an ordinary three-way merge instead of an unrelated-histories
  conflict on every file. Same role as the `Add 'docs/<doc>/' …` marker above.
- The `merge=ours` entries in `.gitattributes` need `git config
  merge.ours.driver true` in each clone. `bootstrap.sh` sets it.

## Experiment code

- Everything is configured through Hydra. Read from the config, never from
  `argv` or the current working directory — Hydra changes the CWD at runtime.
  Use `research.paths` to locate anything in the repo.
- A **study** is one file in `code/configs/study/<name>.yaml` plus a directory
  `code/studies/<name>/` holding its results, figure scripts and slurm scripts.
  `study=<name>` must reproduce the experiment exactly.
- Runs must be **deterministic** given a seed. CI re-runs the study and asserts
  the committed results are reproduced byte for byte. This is what justifies
  committing results and figures at all — do not weaken it.
- Determinism has to hold **across machines**, and CI runs on a different one
  than yours. Two things break it silently, so both are handled centrally and
  must stay handled: float columns are **rounded** (`RESULT_DECIMALS` in
  `code/src/research/tasks/train.py`) before the parquet is written, because
  numpy dispatches to whatever BLAS the wheel found — Accelerate on macOS,
  OpenBLAS in CI — and the summation orders disagree in the last bits; and
  figures use only **DejaVu Sans**, which ships inside matplotlib, because a
  system font such as Helvetica embeds different bytes on every machine.
- Write raw per-run output to the gitignored run directory; write **one small
  aggregated table** to `code/studies/<name>/results/`. Checkpoints, W&B output
  and datasets never enter git.
- `code/vendor/` holds upstream templates vendored via `git subtree`. It is
  excluded from linting and is **not yours to edit for this project's sake** —
  such changes are lost on the next `make vendor-update` and turn every later one
  into a conflict. Layer your own code in `code/src/research/`. The one exception
  is a fix that genuinely belongs upstream: commit it **alone**, touching nothing
  outside `code/vendor/<name>/`, and send it with `make vendor-push`. See
  "Upstreams".

## Data

Everything that is not code, results or prose — datasets, checkpoints,
downloaded weights, W&B offline runs — goes in **`data/`**. Its contents are
gitignored; only `data/README.md` is tracked, so the directory exists on a fresh
clone.

- Locate it with `research.paths.repo_root() / "data"` or the Hydra
  `${paths.data_dir}`. **Never** hardcode a path or rely on the working
  directory — Hydra changes the CWD at runtime.
- Do not commit anything from `data/`. If something there feels worth
  committing, it belongs in `code/studies/<name>/results/` in aggregated form.
- On a cluster, `paths=default_linux` reads `$DATA_DIR` and falls back to `data/`.

## Dev container

`.devcontainer/base` is a **git submodule** of
[cuda-python-devcontainer](https://github.com/raphaelschwinger/cuda-python-devcontainer)
— CUDA, uv, a non-root user matching the host UID/GID, GPU passthrough.

```bash
make devcontainer-init      # after cloning: fetch the submodule
make devcontainer-update    # move to the latest upstream commit, then commit the bump
```

**Do not edit anything under `.devcontainer/base/` on the pinned commit** — it is
upstream and shared across projects, so changes there are lost on the next
update. Project-specific settings go in `.devcontainer/devcontainer.json`, which
layers on top of it. To change the container itself, work on a branch of the
upstream repository via `make devcontainer-contribute BRANCH=<name>` and re-pin
once it merges. See "Upstreams".

`data/` is inside the workspace and therefore already visible in the container.
Only when data must live on bulk storage do you set `RESEARCH_DATA_DIR` and
uncomment the override mount — see `data/README.md`.

## Scope discipline

- Prefer minimal diffs; match the existing naming and structure.
- **Only create git commits when the user explicitly asks.**
- Do not write paper narrative unless requested — section stubs are placeholders.
- Do not add dependencies without saying so; the lockfile is shared by everything.
- When a check fails, fix the cause. Do not disable the check.
