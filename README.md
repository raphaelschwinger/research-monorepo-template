# Research Monorepo Template

A template for repositories where **the paper and the code that produces its
numbers live in the same tree**. One bibliography, one environment, one command
that rebuilds results, figures and PDF — and a check that fails when a figure no
longer matches the data behind it.

> Agents: read [`AGENTS.md`](AGENTS.md) first.

## Why

Papers and experiments normally live in separate repositories. Figures then
travel by hand and go stale silently: nothing connects the PDF in the paper to
the script that drew it. In addition, tooling is provided to enable syncing to an Overleaf repo in case your colleges want to use this platform.

```
references.bib          single source of truth for every document
docs/<document>/        one LaTeX document each; syncs to Overleaf as a subtree
docs/documentation/     this handbook, after bootstrap.sh moves it here
docs/notes/             place for your notes
figures/                hand-authored draw.io schematics + export pipeline
code/                   all experiment code
  src/research/           the installable package
  configs/                Hydra config tree
  studies/<name>/         per-study results, figure scripts, slurm scripts
  vendor/                 upstream ML templates, vendored via git subtree
tools/                  bib materialization, Overleaf sync, staleness checks
  templates/              LaTeX document templates (IEEE, arXiv)
data/                   datasets, checkpoints, downloads — gitignored
.devcontainer/          CUDA + uv dev container (base/ is a git submodule)
```

## Quickstart

```bash
gh repo create my-project --template <this-repo> --private --clone
cd my-project
./bootstrap.sh          # names your project, renames the example, self-destructs
```

`bootstrap.sh` fetches the dev container submodule for you and wires up a
`template` remote, so this project can keep pulling improvements from the
template it came from — see [below](#staying-in-sync-with-upstreams). On a clone
that skipped submodules, run `make devcontainer-init`.

It also moves **this file** — the template handbook you are reading — to
`docs/documentation/README.md`, and puts a project README in its place, filled
in with your project name, paper and study. The skeleton it starts from is
[at the bottom of this file](#the-project-readme).

Then:

```bash
make            # list every target
make setup      # uv sync   (add --extra ml for torch)
make all        # results -> figures -> paper
make check      # everything CI checks
```

The shipped example runs in about a second on CPU and exercises the whole chain,
so a fresh clone is provably working before you change anything.

## How it fits together

```
code/studies/<s>/results/*.parquet        run: make results     [committed, small]
        │
        │  code/studies/<s>/figures/*.py  run: make plots
        ▼
docs/<doc>/figures/*.pdf                                        [committed]
        │
references.bib ──make sync-bib──► docs/<doc>/references.bib     [generated copy]
        │                                  │
        └──────────────► docs/<doc>/main.tex   run: make paper
                                           │
                                           └──make sync-paper──► Overleaf
```

Three ideas do the work:

**One bibliography.** Only the root `references.bib` is edited by hand. Each
document gets a verbatim generated copy, because Overleaf compiles a document
directory in isolation and cannot see the repository root. `make check-generated`
fails if a copy has drifted.

**Figures carry provenance.** `research.plotting.save_figure` records the script
and the content hash of every input alongside the PDF. Change the results without
rebuilding, and the build fails instead of shipping a stale plot. Figure PDFs are
committed and byte-stable, so anyone — including Overleaf — can compile the paper
without a GPU or a Python environment.

**Overleaf via subtree.** Overleaf syncs a whole repository, so each paper gets a
small satellite repo that `git subtree` maps `docs/<doc>/` onto. Coauthors keep
working in Overleaf; `make pull-paper` brings their prose back and lifts any
bibliography entries they added into the root file.

## Switching venue formats

Your writing lives in `metadata.tex`, `abstract.tex`, `text.tex` and
`acronyms.tex`. `main.tex` — the document class, packages and author block — is
generated from a template, so changing format does not touch a word of the prose:

```bash
make templates                                          # list them
make set-template PAPER=paper-example TEMPLATE=arxiv-custom
make paper
```

| Template | Look |
|---|---|
| `ieee-conference` | IEEEtran, two column, conference |
| `ieee-journal` | IEEEtran, two column, transactions |
| `arxiv-kourgeorge` | [kourgeorge/arxiv-style](https://github.com/kourgeorge/arxiv-style), upstream |
| `arxiv-custom` | a patched arxiv-style living in this repo — edit it in `tools/templates/` |

Cite with `\citep` / `\citet` (every template loads `natbib`) and put any new
prose-level macro in `tools/templates/_shared/researchcommon.sty`. Those two
habits are what keep `text.tex` compiling under all four.

## Requirements

| Tool | For | Install |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | Python environment | `brew install uv` |
| TeX Live / MacTeX | `latexmk`, `pdflatex` | `brew install --cask mactex` |
| draw.io desktop | schematic SVG export (optional) | `brew install --cask drawio` |
| Inkscape | schematic PDF/PNG without opaque labels (optional) | `brew install inkscape` |
| `mystmd` | notes site (optional) | `npm install -g mystmd` |
| `gh` | creating Overleaf satellite repos (optional) | `brew install gh` |
| Docker + VS Code Dev Containers | GPU dev container (optional) | see below |

Python 3.12. One `uv.lock` covers the whole repository.

`.gitattributes` marks the generated files under `docs/` as `merge=ours`, which
only takes effect once a driver by that name exists. `bootstrap.sh` sets it; on a
clone that skipped bootstrap, set it once — it is per-clone config and cannot be
committed:

```bash
git config merge.ours.driver true
```

## Dev container and data

`.devcontainer/base` is a git submodule of
[cuda-python-devcontainer](https://github.com/raphaelschwinger/cuda-python-devcontainer):
CUDA, uv, a non-root user matching your host UID/GID, `--gpus all`.
`.devcontainer/devcontainer.json` layers this project's settings on top — edit
that, never anything under `base/`.

```bash
make devcontainer-init      # fetch the submodule (bootstrap does this for you)
make devcontainer-update    # bump to the latest upstream, then commit the change
```

To fix something *in* the container rather than around it, see
[Staying in sync with upstreams](#staying-in-sync-with-upstreams).

**Datasets, checkpoints and downloads go in `data/`.** Its contents are
gitignored; only `data/README.md` is tracked so the directory always exists.
Because the workspace is bind-mounted, `data/` is already there inside the
container with no configuration.

When the data must live on bulk storage instead, set `RESEARCH_DATA_DIR` and
uncomment the override mount in `.devcontainer/devcontainer.json`:

```bash
export RESEARCH_DATA_DIR=/datahome/you/thisproject
```

Code reaches it through `research.paths` or the Hydra `${paths.data_dir}` —
never a hardcoded path, since Hydra changes the working directory at runtime.

## Common tasks

| Task | Command |
|---|---|
| Run the study | `make results` |
| Rebuild all figures | `make figures` |
| Compile the paper | `make paper` |
| Add a second document | `make new-paper NAME=paper-neurips26 TITLE="..."` |
| List document templates | `make templates` |
| Switch venue format | `make set-template PAPER=<doc> TEMPLATE=<name>` |
| Add a bibliography entry | edit `references.bib`, then `make sync-bib` |
| Word count | `make wordcount` |
| Diff against an earlier version | `make diff OLD=<git-ref>` |
| Submission bundle (arXiv / PDF eXpress) | `make arxiv` |
| Push to Overleaf | `make sync-paper` |
| Pull coauthor changes | `make pull-paper` |
| Vendor an upstream ML template | `make vendor-add NAME=x URL=git@...` |
| Refresh a vendored template | `make vendor-update NAME=x` |
| Send a vendored-tree fix upstream | `make vendor-push NAME=x BRANCH=fix-y` |
| Pull improvements from the template | `make template-update` |
| Send a fix back to the template | `make template-contribute BRANCH=fix-x COMMITS="<sha>"` |

## Setting up Overleaf

1. `gh repo create <you>/<paper-repo> --private`
2. Put its SSH URL in `docs/<doc>/.overleaf.yml`
3. `make sync-paper PAPER=<doc>`
4. In Overleaf: **Menu → GitHub → link** that repository

From then on, `make sync-paper` pushes and `make pull-paper` pulls. Overleaf's
GitHub integration creates dated branches on the satellite — merge those into its
`main` before pulling.

## Staying in sync with upstreams

Four things in this repository come from somewhere else, and none of them is a
one-way copy. Each can be refreshed, and each can take a fix back:

| Upstream | Pull updates in | Send a fix back |
|---|---|---|
| the template this project came from | `make template-update` | `make template-contribute BRANCH=… COMMITS=…` |
| `code/vendor/<name>` — vendored ML template | `make vendor-update NAME=…` | `make vendor-push NAME=… BRANCH=…` |
| `.devcontainer/base` — the dev container | `make devcontainer-update` | `make devcontainer-contribute BRANCH=…` |
| `tools/templates/*/arxiv.sty` — a LaTeX style | `curl` a pinned commit | a PR to the style's own repository |

The first three are real git histories, not snapshots. That is the whole design:
a fork you cannot merge back from is a fork you stop updating.

### The template this project came from

GitHub's "Use this template" copies a tree, **not a history** — so a generated
project shares no commit with the template and `git merge` refuses as unrelated.
`bootstrap.sh` closes that gap on the way through: it adds a `template` remote
from `.template-upstream.yml` and records a merge base with an `ours` merge that
changes not one file. From then on:

```bash
make template-update    # merge template improvements made since your copy
```

It is an ordinary three-way merge carrying only what came after your link point.
**Expect conflicts in the handful of files `bootstrap.sh` rewrote for you** — the
`STUDY` default in the Makefile, the renamed example document and study. Keep
your version in those. The substance of a template update lands in `tools/`,
`Makefile`, `figures/tools/` and `.github/`, which bootstrap does not touch.
This handbook is moved rather than edited, so updates to it follow the rename
into `docs/documentation/README.md` and merge cleanly; your own root `README.md`
is yours alone and the template never touches it. To take one fix rather than
everything, cherry-pick instead:

```bash
git fetch template && git log --oneline HEAD..template/main
git cherry-pick -x <commit>
```

Going the other way, your commits cannot be pushed to the template directly —
they carry your paper. `template-contribute` branches off the template tip and
replays only the commits you name onto it:

```bash
make template-contribute BRANCH=fix-latexmk COMMITS="a1b2c3d"
```

It prints the `gh repo fork` / `git push` / `gh pr create` lines to finish with.
Keep such a commit **generic and self-contained** — a fix to `tools/`, a Makefile
target, a template preamble — and it will apply cleanly upstream.

On a project that was bootstrapped before any of this existed, link it once by
naming the template commit you originally copied:

```bash
make template-link REF=<commit>     # git log --oneline template/main to find it
```

Without `REF` it links at the current tip, which silently writes off every
improvement made before today — the command says so and asks first.

### Vendored ML templates

`code/vendor/<name>/` holds an upstream repository as a git **subtree**: its
files sit in this tree, so they import normally and join the uv workspace, while
staying a real mergeable history. `code/vendor/vendors.yml` records where each
one came from, so refreshing needs only the name:

```bash
make vendor-add NAME=lightning-hydra URL=https://github.com/<org>/<repo>.git
make vendor-update NAME=lightning-hydra
```

Neither uses `--squash`. Squashing looks tidier and quietly forecloses the return
path: the ancestry it discards is exactly what `git subtree split` needs to
produce a patch series. To send a fix back, commit it **alone** — one commit
touching nothing outside `code/vendor/<name>/` — then:

```bash
make vendor-push NAME=lightning-hydra BRANCH=fix-seed
```

You will not have write access to someone else's template, so the command prints
the fork-and-PR variant for that case. The standing rule still holds for
everything else: **do not edit vendored trees for project-specific reasons.**
Those edits are lost on the next update and turn every later one into a conflict.
Layer your own code in `code/src/research/`.

### The dev container

`.devcontainer/base` is a submodule, so contributing back means working inside
it, on a branch, and then re-pinning:

```bash
make devcontainer-contribute BRANCH=fix-cuda-12-8
# edit under .devcontainer/base/, commit and push there, open the PR
make devcontainer-update     # after it merges, pin the new commit
git add .devcontainer/base && git commit
```

The submodule is cloned over HTTPS so a fresh clone needs no keys; that also
means it cannot push. `devcontainer-contribute` sets an SSH **push** URL and
leaves the fetch URL alone, which is the whole reason it exists as a target.

### LaTeX styles

`arxiv.sty` under `tools/templates/arxiv-kourgeorge/` is vendored verbatim from
[kourgeorge/arxiv-style](https://github.com/kourgeorge/arxiv-style) at a pinned
commit recorded in that directory's `README.md`; refreshing it is a `curl` and a
reviewable diff. It has no automated return path — a fix there is an ordinary
GitHub PR to that repository. `arxiv-custom.sty` is deliberately **ours**, a
patched fork that goes nowhere upstream; edit it in place.

## Conventions

Documented in [`AGENTS.md`](AGENTS.md), which is written for AI assistants but is
the authoritative reference for humans too. The parts worth knowing before your
first commit:

- Never hand-edit a generated file; regenerate it.
- Runs must be deterministic given a seed — CI enforces it byte for byte, on a
  different machine than yours: round floats before writing a results table, and
  never let a figure depend on a system font.
- Commit aggregated results, never raw runs or checkpoints.
- Verify every citation. Never fabricate one.
- Commit both `.drawio` sources and their exports. `make drawio` and
  `make paper` copy each `.drawio.pdf` into any `docs/<document>/figures/`
  that includes it (Overleaf cannot see the repo-root `figures/` tree).

## License

Add your own before publishing.

---

## The project README

Everything above documents the *template*. A project generated from it needs a
README about the research, not about the machinery — so `bootstrap.sh` moves
this file to `docs/documentation/README.md` (verbatim, so template updates to it
keep merging cleanly) and writes the skeleton below to `README.md`, substituting
the `{{...}}` placeholders with what you answered.

To regenerate or restore it later, copy the block between the two
`PROJECT-README-SKELETON` markers in `docs/documentation/README.md`.

<!-- PROJECT-README-SKELETON:START -->
<div align="center">

# {{PROJECT_NAME}}

[![python](https://img.shields.io/badge/-Python_3.12-3776ab?logo=python&logoColor=white)](https://www.python.org/)
[![uv](https://img.shields.io/badge/-uv-de5fe9?logo=uv&logoColor=white)](https://docs.astral.sh/uv/)
[![hydra](https://img.shields.io/badge/config-Hydra_1.3-89b8cd)](https://hydra.cc/)
[![ruff](https://img.shields.io/badge/code%20style-ruff-d7ff64?logo=ruff&logoColor=black)](https://docs.astral.sh/ruff/)
[![template](https://img.shields.io/badge/-research--monorepo--template-017F2F?style=flat&logo=github&labelColor=gray)]({{TEMPLATE_URL}})
<br>
[![paper](https://img.shields.io/badge/paper-arXiv:XXXX.XXXXX-b31b1b.svg)](https://arxiv.org/)
[![venue](https://img.shields.io/badge/venue-{{VENUE_BADGE}}-4b44ce.svg)](#)

**{{PAPER_TITLE}}**

{{AUTHOR_NAME}} · {{AFFILIATION}}

</div>

## Description

<!-- What question does this project answer, and what is the short version of
     the answer? Two or three sentences — the abstract lives in the paper. -->

## Installation

```bash
git clone <this-repo> && cd {{PROJECT_SLUG}}
make setup                 # uv sync   (add: uv sync --extra ml   for torch)
```

Needs Python 3.12, [uv](https://docs.astral.sh/uv/) and a TeX distribution for
the paper. A CUDA dev container is in `.devcontainer/` — `make devcontainer-init`
after cloning, then reopen the folder in it.

## How to run

```bash
make all                   # results -> figures -> paper, the whole chain
make results               # run the study, write aggregated results
make plots                 # rebuild every data figure from those results
make paper                 # compile docs/{{PAPER_SLUG}} -> build/main.pdf
make check                 # what CI checks
```

Experiments are configured with Hydra; a *study* is one config plus one results
directory, and `study=<name>` reproduces it exactly:

```bash
uv run python -m research.tasks.train study={{STUDY_SLUG}}
uv run python -m research.tasks.train study={{STUDY_SLUG}} seed=1 trainer.max_epochs=20
```

<!-- List the studies as you add them:

| Study | What it answers | Results |
|---|---|---|
| `{{STUDY_SLUG}}` | ... | `code/studies/{{STUDY_SLUG}}/results/` |
-->

## Layout

| Path | Holds |
|---|---|
| `docs/{{PAPER_SLUG}}/` | the paper — write in `metadata`/`abstract`/`text`/`acronyms.tex` |
| `docs/documentation/` | how this repository works: bib, figures, Overleaf, upstreams |
| `docs/notes/` | background notes (MyST) |
| `references.bib` | the single bibliography; the only one edited by hand |
| `code/src/research/` | the installable package |
| `code/configs/` | Hydra configs |
| `code/studies/{{STUDY_SLUG}}/` | results, figure scripts, slurm scripts |
| `figures/` | hand-authored draw.io schematics |
| `data/` | datasets and checkpoints — gitignored |

Results and figure PDFs are committed and reproducible: CI re-runs the study and
requires the committed files back byte for byte. Never hand-edit a generated
file — regenerate it. The rules are in
[`docs/documentation/README.md`](docs/documentation/README.md) and, for AI
assistants, [`AGENTS.md`](AGENTS.md).

## Citation

```bibtex
@misc{{{CITE_KEY}},
  title  = {{{PAPER_TITLE}}},
  author = {{{AUTHOR_NAME}}},
  year   = {{{YEAR}}},
}
```

## License

<!-- Add one before publishing. -->
<!-- PROJECT-README-SKELETON:END -->
