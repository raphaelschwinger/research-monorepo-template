# =============================================================================
# Research monorepo — one entry point for papers, experiments and figures.
#
#   make            list the targets
#   make setup      create the environment
#   make all        results -> figures -> paper, the whole chain
#
# PAPER defaults to the first document under docs/ that has a main.tex, so the
# common case needs no arguments even after bootstrap.sh renames things.
# =============================================================================

SHELL := /bin/bash
.SHELLFLAGS := -eu -o pipefail -c

PYTHON := uv run python
PAPER ?= $(notdir $(patsubst %/,%,$(dir $(firstword $(wildcard docs/*/main.tex)))))
STUDY ?= example

DOCS := $(patsubst docs/%/main.tex,%,$(wildcard docs/*/main.tex))
FIGURE_SCRIPTS := $(wildcard code/studies/*/figures/*.py)

.DEFAULT_GOAL := help
.PHONY: help all setup results plots drawio figures check-figures sync-bib \
        bib-absorb check-generated paper papers watch notes clean clean-all \
        lint format test check sync-paper pull-paper arxiv wordcount diff \
        vendor-add vendor-update templates set-template new-paper \
        devcontainer-init devcontainer-update

# --- meta --------------------------------------------------------------------

help:  ## show this help
	@echo "Research monorepo — targets (PAPER=$(PAPER), STUDY=$(STUDY))"
	@echo
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
	  | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'
	@echo
	@echo "Documents: $(DOCS)"

all: results figures paper  ## rebuild everything: results -> figures -> paper

setup:  ## create the uv environment (add --extra ml for torch)
	uv sync
	@echo
	@echo "environment ready. For the ML stack:  uv sync --extra ml"

# --- experiments -------------------------------------------------------------

results:  ## run the study and write aggregated results (CPU, deterministic)
	$(PYTHON) -m research.tasks.train study=$(STUDY)

# --- figures -----------------------------------------------------------------

figures: drawio plots  ## rebuild every figure (schematics + data plots)

plots:  ## render data figures from committed results into docs/*/figures/
	@if [ -z "$(FIGURE_SCRIPTS)" ]; then echo "no figure scripts found"; exit 0; fi
	@for script in $(FIGURE_SCRIPTS); do \
	  echo "--> $$script"; \
	  $(PYTHON) "$$script"; \
	done

drawio:  ## export figures/*.drawio to svg/png/pdf (needs the draw.io desktop CLI)
	@if ls figures/*.drawio >/dev/null 2>&1; then \
	  figures/tools/build-drawio-svg.sh; \
	else \
	  echo "no .drawio sources under figures/ — skipping"; \
	fi

check-figures:  ## verify draw.io SVG exports are normalized for light/dark mode
	@if ls figures/*.drawio.svg >/dev/null 2>&1; then \
	  $(PYTHON) figures/tools/theme-drawio-svg.py --check; \
	else \
	  echo "no .drawio.svg exports — skipping"; \
	fi

# --- bibliography ------------------------------------------------------------

sync-bib:  ## materialize the root references.bib into every document directory
	$(PYTHON) tools/sync_paper.py materialize

bib-absorb:  ## lift bib entries added on Overleaf back into the root bib
	$(PYTHON) tools/bib_absorb.py --paper $(PAPER)

check-generated:  ## fail if any generated file (bib copy, figure) is stale
	$(PYTHON) tools/check_generated.py

# --- documents ---------------------------------------------------------------

# `-norc -r .latexmkrc` makes the build hermetic: it skips the system and user
# rc files and reads only the project one. Without this, a global ~/.latexmkrc
# (a copy of Overleaf's, with overleaf_pre/post_process hooks, is common on
# these machines) silently participates in every build.
LATEXMK := latexmk -norc -r .latexmkrc

templates:  ## list the available document templates
	$(PYTHON) tools/set_template.py --list

set-template:  ## switch docs/$(PAPER) to TEMPLATE=<name> (FORCE=1 to discard main.tex edits)
	@test -n "$(TEMPLATE)" || { echo "usage: make set-template PAPER=<doc> TEMPLATE=<name> [FORCE=1]"; echo; $(MAKE) --no-print-directory templates; exit 1; }
	$(PYTHON) tools/set_template.py --paper $(PAPER) --template $(TEMPLATE) $(if $(FORCE),--force,)

new-paper:  ## scaffold a new document: make new-paper NAME=paper-x TITLE="..." [TEMPLATE=...]
	@test -n "$(NAME)" || { echo 'usage: make new-paper NAME=<dir> TITLE="..." [TEMPLATE=<name>]'; exit 1; }
	$(PYTHON) tools/new_paper.py $(NAME) $(if $(TITLE),--title "$(TITLE)",) $(if $(TEMPLATE),--template $(TEMPLATE),)

paper:  ## compile docs/$(PAPER) -> docs/$(PAPER)/build/main.pdf
	@test -n "$(PAPER)" || { echo "error: no document found under docs/"; exit 1; }
	cd docs/$(PAPER) && $(LATEXMK)

papers:  ## compile every document under docs/
	@for doc in $(DOCS); do echo "--> $$doc"; $(MAKE) --no-print-directory paper PAPER=$$doc; done

watch:  ## continuously recompile docs/$(PAPER) on change
	cd docs/$(PAPER) && $(LATEXMK) -pvc

notes:  ## serve the MyST notes site (needs: npm install -g mystmd)
	cd docs/notes && myst start

wordcount:  ## word count for docs/$(PAPER)
	cd docs/$(PAPER) && texcount -inc -sum main.tex

diff:  ## latexdiff docs/$(PAPER) against OLD=<git-ref>
	@test -n "$(OLD)" || { echo "usage: make diff OLD=<git-ref> [PAPER=...]"; exit 1; }
	@rm -rf build/$(PAPER)-diff && mkdir -p build/$(PAPER)-diff/old
	# Materialize the whole document as it was, so --flatten can resolve the
	# \input{}s on both sides. Diffing main.tex alone would show nothing: it is
	# generated from the template, and the prose lives in text.tex.
	git archive $(OLD) docs/$(PAPER) | tar -x -C build/$(PAPER)-diff/old --strip-components=2
	@test -f build/$(PAPER)-diff/old/main.tex || { \
	  echo "error: docs/$(PAPER) does not exist at $(OLD) — nothing to diff against."; \
	  echo "       Pick a ref where the document already existed:"; \
	  echo "         git log --oneline -- docs/$(PAPER)"; exit 1; }
	latexdiff --flatten build/$(PAPER)-diff/old/main.tex docs/$(PAPER)/main.tex \
	  > build/$(PAPER)-diff/main.tex
	@cp docs/$(PAPER)/references.bib build/$(PAPER)-diff/
	@cp docs/$(PAPER)/*.sty docs/$(PAPER)/*.cls docs/$(PAPER)/*.bst docs/$(PAPER)/orcid.pdf \
	  build/$(PAPER)-diff/ 2>/dev/null || true
	@cp -r docs/$(PAPER)/figures build/$(PAPER)-diff/ 2>/dev/null || true
	cd build/$(PAPER)-diff && latexmk -norc -pdf -interaction=nonstopmode main.tex
	@echo "wrote build/$(PAPER)-diff/main.pdf"

arxiv: check-generated  ## flat submission bundle for arXiv / IEEE PDF eXpress
	$(MAKE) --no-print-directory paper PAPER=$(PAPER)
	@rm -rf build/$(PAPER)-arxiv build/$(PAPER)-arxiv.zip
	@mkdir -p build/$(PAPER)-arxiv
	cp docs/$(PAPER)/main.tex docs/$(PAPER)/references.bib build/$(PAPER)-arxiv/
	# The prose files main.tex \input{}s, plus any vendored class/style the
	# template needs (arxiv.sty is not on arXiv's TeX Live either) and the
	# ORCID icon the arxiv templates embed in the author block.
	@for f in metadata.tex abstract.tex text.tex acronyms.tex orcid.pdf; do \
	  cp "docs/$(PAPER)/$$f" build/$(PAPER)-arxiv/ 2>/dev/null || true; \
	done
	@cp docs/$(PAPER)/*.sty docs/$(PAPER)/*.cls docs/$(PAPER)/*.bst build/$(PAPER)-arxiv/ 2>/dev/null || true
	# Ship the built .bbl so the submission system never has to run BibTeX.
	cp docs/$(PAPER)/build/main.bbl build/$(PAPER)-arxiv/
	# Flatten figures/ into the top level; \graphicspath's {./} fallback finds them.
	@cp docs/$(PAPER)/figures/*.pdf docs/$(PAPER)/figures/*.png build/$(PAPER)-arxiv/ 2>/dev/null || true
	cd build/$(PAPER)-arxiv && zip -r ../$(PAPER)-arxiv.zip .
	@echo "wrote build/$(PAPER)-arxiv.zip"

# --- Overleaf ----------------------------------------------------------------

sync-paper: check-generated  ## push docs/$(PAPER) to its Overleaf satellite repo
	$(PYTHON) tools/sync_paper.py push --paper $(PAPER)

pull-paper:  ## pull coauthor changes back from the Overleaf satellite repo
	$(PYTHON) tools/sync_paper.py pull --paper $(PAPER)

# --- vendored upstream template ----------------------------------------------

vendor-add:  ## vendor an upstream ML template: make vendor-add NAME=x URL=git@...
	@test -n "$(NAME)" -a -n "$(URL)" || { echo "usage: make vendor-add NAME=<dir> URL=<git-url> [REF=main]"; exit 1; }
	git subtree add --prefix=code/vendor/$(NAME) $(URL) $(or $(REF),main) --squash
	@echo "vendored into code/vendor/$(NAME); it is now a uv workspace member — run: uv sync"

vendor-update:  ## pull upstream changes: make vendor-update NAME=x URL=git@...
	@test -n "$(NAME)" -a -n "$(URL)" || { echo "usage: make vendor-update NAME=<dir> URL=<git-url> [REF=main]"; exit 1; }
	git subtree pull --prefix=code/vendor/$(NAME) $(URL) $(or $(REF),main) --squash

# --- dev container ------------------------------------------------------------

devcontainer-init:  ## fetch .devcontainer/base (run once after cloning)
	git submodule update --init --recursive
	@echo "ready — reopen the folder in the dev container"

devcontainer-update:  ## update .devcontainer/base to the latest upstream commit
	git submodule update --remote .devcontainer/base
	@git -C .devcontainer/base log --oneline -1
	@echo "commit .devcontainer/base to pin the new revision"

# --- quality -----------------------------------------------------------------

check: lint test check-generated check-figures  ## everything CI checks

lint:  ## ruff check + format check
	uv run ruff check .
	uv run ruff format --check .

format:  ## apply ruff formatting and autofixes
	uv run ruff check --fix .
	uv run ruff format .

test:  ## run the test suite
	uv run pytest

# --- cleaning ----------------------------------------------------------------

clean:  ## remove build artifacts (keeps committed results and figures)
	@for doc in $(DOCS); do (cd docs/$$doc && latexmk -C >/dev/null 2>&1) || true; done
	rm -rf build docs/*/build docs/notes/_build
	find . -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true

clean-all: clean  ## also remove the environment and raw run output
	rm -rf .venv logs outputs multirun
