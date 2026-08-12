#!/usr/bin/env bash
# Turn this template into a real project.
#
#   ./bootstrap.sh
#
# Renames the example document and study, fills in the placeholders, optionally
# vendors an upstream ML template, and deletes itself. Run it once, right after
# cloning or after "Use this template" on GitHub.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"

if [ ! -f references.bib ] || [ ! -d docs ]; then
  echo "error: run this from the repository root" >&2
  exit 1
fi

# --- portability: BSD sed (macOS) and GNU sed disagree about -i --------------
sed_i() {
  if sed --version >/dev/null 2>&1; then sed -i "$@"; else sed -i '' "$@"; fi
}

# ask <prompt> [default]  — re-asks until non-empty when there is no default.
ask() {
  local prompt="$1" default="${2:-}" reply
  if [ -n "$default" ]; then
    read -r -p "$prompt [$default]: " reply || true
    echo "${reply:-$default}"
  else
    while :; do
      read -r -p "$prompt: " reply || { echo "" ; return; }
      [ -n "$reply" ] && { echo "$reply"; return; }
    done
  fi
}

# ask_optional <prompt>  — blank is a valid answer, meaning "skip".
ask_optional() {
  local reply
  read -r -p "$1: " reply || true
  echo "$reply"
}

slugify() {
  echo "$1" | tr '[:upper:] ' '[:lower:]-' | tr -cd '[:alnum:]-' | sed 's/--*/-/g;s/^-//;s/-$//'
}

echo
echo "Research monorepo — bootstrap"
echo "-----------------------------"
echo

PROJECT_NAME=$(ask "Project name (human readable)" "$(basename "$PWD")")
AUTHOR_NAME=$(ask "Author name" "$(git config user.name 2>/dev/null || echo '')")
AUTHOR_EMAIL=$(ask "Author email" "$(git config user.email 2>/dev/null || echo '')")
AFFILIATION=$(ask "Affiliation" "Institution")

echo
PAPER_TITLE=$(ask "First paper: title" "$PROJECT_NAME")
PAPER_SLUG=$(ask "First paper: directory name under docs/" "paper-$(slugify "$PROJECT_NAME")")
VENUE=$(ask_optional "First paper: venue (blank if undecided)")

echo
echo "  Available templates (switch later with: make set-template PAPER=... TEMPLATE=...)"
for d in tools/templates/*/main.tex; do
  t=$(basename "$(dirname "$d")")
  desc=$(sed -n 's/^description: *//p' "$(dirname "$d")/template.yml" 2>/dev/null)
  printf "    %-20s %s\n" "$t" "$desc"
done
PAPER_TEMPLATE=$(ask "First paper: template" "ieee-conference")
if [ ! -f "tools/templates/$PAPER_TEMPLATE/main.tex" ]; then
  echo "error: no template named '$PAPER_TEMPLATE'" >&2
  exit 1
fi

echo
STUDY_SLUG=$(ask "First study: directory name under code/studies/" "$(slugify "$PROJECT_NAME")")

echo
echo "  The dev container (CUDA + uv, GPU passthrough) is a git submodule of"
echo "  github.com/raphaelschwinger/cuda-python-devcontainer."
KEEP_DEVCONTAINER=$(ask "Keep the dev container? [y/n]" "y")

echo
VENDOR_URL=$(ask_optional "Vendor an upstream ML template? git URL, or blank to skip")
VENDOR_NAME=""
if [ -n "$VENDOR_URL" ]; then
  VENDOR_NAME=$(ask "  vendor directory name under code/vendor/" \
    "$(basename "$VENDOR_URL" .git)")
  VENDOR_REF=$(ask "  branch" "main")
fi

echo
echo "Summary"
echo "  project      $PROJECT_NAME"
echo "  author       $AUTHOR_NAME <$AUTHOR_EMAIL>, $AFFILIATION"
echo "  paper        docs/$PAPER_SLUG   \"$PAPER_TITLE\"${VENUE:+  ($VENUE)}"
echo "  template     $PAPER_TEMPLATE"
case "$KEEP_DEVCONTAINER" in
  [yY]*) echo "  devcontainer .devcontainer/ (submodule)" ;;
  *)     echo "  devcontainer removed" ;;
esac
echo "  study        code/studies/$STUDY_SLUG"
[ -n "$VENDOR_URL" ] && echo "  vendor       code/vendor/$VENDOR_NAME  <- $VENDOR_URL ($VENDOR_REF)"
echo
read -r -p "Proceed? [y/N] " confirm
case "$confirm" in [yY]*) ;; *) echo "aborted"; exit 1 ;; esac

# --- merge driver -------------------------------------------------------------
# .gitattributes marks the generated files under docs/ as `merge=ours`, but that
# attribute does nothing until a driver by that name exists. Without this, an
# Overleaf or template merge silently three-way-merges files that are supposed
# to be regenerated. It is per-clone config, so it cannot be committed.
git config merge.ours.driver true

# --- link the template history -----------------------------------------------
# "Use this template" copies a tree, not a history: this repository shares no
# commit with the template, so a later `git merge template/main` would refuse as
# unrelated. Record the merge base now, while the tree is still pristine and
# identical to the template — an `ours` merge that changes not one file and
# exists purely so the two histories become relatable. See tools/template_sync.py.
TEMPLATE_URL=$(sed -n 's/^upstream: *//p' .template-upstream.yml 2>/dev/null | head -1)
TEMPLATE_BRANCH=$(sed -n 's/^branch: *//p' .template-upstream.yml 2>/dev/null | head -1)
TEMPLATE_BRANCH=${TEMPLATE_BRANCH:-main}

if [ -n "$TEMPLATE_URL" ]; then
  echo
  echo "linking template history ($TEMPLATE_URL) ..."
  if [ -z "$(git log --oneline -1 2>/dev/null)" ]; then
    git add -A && git commit -qm "Initial commit from research monorepo template"
  fi
  git remote remove template >/dev/null 2>&1 || true
  if git remote add template "$TEMPLATE_URL" &&
     git fetch -q template "$TEMPLATE_BRANCH" 2>/dev/null; then
    TEMPLATE_BASE=$(git rev-parse "template/$TEMPLATE_BRANCH")
    git merge -s ours --no-commit --allow-unrelated-histories -q "$TEMPLATE_BASE"
    git commit -q --no-verify -m "Link template history at ${TEMPLATE_BASE:0:12}

Establishes the merge base between this project and the template it
was generated from. Changes no files. See README.md, 'Staying in sync
with upstreams'.

template-upstream: $TEMPLATE_URL
template-commit: $TEMPLATE_BASE"
    git update-ref refs/template/base "$TEMPLATE_BASE"
    echo "  linked at ${TEMPLATE_BASE:0:12} — 'make template-update' works from here on"
  else
    echo "  warning: could not reach the template. Link it later with:"
    echo "             make template-link REF=<the template commit you copied>"
  fi
fi

# --- rename the example document --------------------------------------------
if [ "$PAPER_SLUG" != "paper-example" ]; then
  git mv docs/paper-example "docs/$PAPER_SLUG" 2>/dev/null || mv docs/paper-example "docs/$PAPER_SLUG"
fi

# --- rename the example study ------------------------------------------------
if [ "$STUDY_SLUG" != "example" ]; then
  git mv code/studies/example "code/studies/$STUDY_SLUG" 2>/dev/null || \
    mv code/studies/example "code/studies/$STUDY_SLUG"
  git mv code/configs/study/example.yaml "code/configs/study/$STUDY_SLUG.yaml" 2>/dev/null || \
    mv code/configs/study/example.yaml "code/configs/study/$STUDY_SLUG.yaml"
fi

# --- substitute placeholders -------------------------------------------------
# Order matters: rewrite the identifiers first, then the prose.
FILES=$(git ls-files 2>/dev/null || find . -type f -not -path './.git/*' -not -path './.venv/*')

for f in $FILES; do
  case "$f" in
    # tools/templates/ is the source of every document's main.tex; substituting
    # the example's names into it would leak this project into future documents.
    # .template-upstream.yml points at the template and must keep doing so.
    bootstrap.sh|*.pdf|*.png|*.parquet|uv.lock|code/vendor/*|tools/templates/*) continue ;;
    .template-upstream.yml) continue ;;
    # README.md is not edited but moved to docs/documentation/ verbatim, so that
    # `make template-update` can follow the rename and merge upstream edits to
    # it cleanly. The project's own README is generated below. See "the project
    # README" further down.
    README.md) continue ;;
  esac
  [ -f "$f" ] || continue

  sed_i \
    -e "s|paper-example|$PAPER_SLUG|g" \
    -e "s|studies/example|studies/$STUDY_SLUG|g" \
    -e "s|study=example|study=$STUDY_SLUG|g" \
    -e "s|study/example|study/$STUDY_SLUG|g" \
    -e "s|^\( *- study: \)example|\1$STUDY_SLUG|g" \
    -e "s|STUDY ?= example|STUDY ?= $STUDY_SLUG|g" \
    -e "s|An Example Paper for the Research Monorepo Template|$PAPER_TITLE|g" \
    -e "s|Author Name|$AUTHOR_NAME|g" \
    -e "s|author@example\.org|$AUTHOR_EMAIL|g" \
    -e "s|^Institution$|$AFFILIATION|g" \
    -e "s|Institution\\\\\\\\|$AFFILIATION\\\\\\\\|g" \
    "$f"
done

# Document metadata: targeted, because the placeholder short title also appears
# as ordinary prose elsewhere in the repository.
# NB: clear the placeholders to `{}`, never to nothing — `\newcommand{\X}` with
# no body is an undefined macro, and hyperref fails obscurely on it.
sed_i \
  -e "s|{Research Monorepo Template}|{$PAPER_TITLE}|" \
  -e "s|{Institution}|{$AFFILIATION}|" \
  -e "s|{reproducibility, research infrastructure, LaTeX}|{}|" \
  -e "s|{cs.DL}|{}|" \
  "docs/$PAPER_SLUG/metadata.tex"

# study_name / results targets inside the config and figure script
sed_i -e "s|^study_name: example|study_name: $STUDY_SLUG|" \
      -e "s|\"example\"|\"$STUDY_SLUG\"|g" \
  "code/configs/train.yaml" "code/configs/study/$STUDY_SLUG.yaml" 2>/dev/null || true
sed_i -e "s|^STUDY = .*|STUDY = \"$STUDY_SLUG\"|" \
      -e "s|^DOCUMENT = .*|DOCUMENT = \"$PAPER_SLUG\"|" \
  "code/studies/$STUDY_SLUG/figures/"*.py 2>/dev/null || true
sed_i -e "s|--job-name=.*|--job-name=$STUDY_SLUG|" \
  "code/studies/$STUDY_SLUG/slurm/train.sbatch" 2>/dev/null || true

# venue, if given
if [ -n "$VENUE" ]; then
  sed_i "s|\*(fill in — conference/journal, edition, location)\*|$VENUE|" \
    "docs/$PAPER_SLUG/AGENTS.md" 2>/dev/null || true
fi
sed_i "s|^- \*\*Template:\*\* \`.*\`|- **Template:** \`$PAPER_TEMPLATE\`|" \
  "docs/$PAPER_SLUG/AGENTS.md" 2>/dev/null || true

# --- the project README -------------------------------------------------------
# The template's README documents the machinery; a project needs a README about
# the research. So the handbook moves to docs/documentation/ *unchanged* — an
# untouched file is a rename git can follow, which keeps `make template-update`
# merging upstream edits to it without conflict — and the skeleton it carries at
# the bottom becomes the new README.md with the answers above filled in.
DOC_HANDBOOK=docs/documentation/README.md

mkdir -p docs/documentation
git mv README.md "$DOC_HANDBOOK" 2>/dev/null || mv README.md "$DOC_HANDBOOK"

TEMPLATE_LINK=${TEMPLATE_URL%.git}
TEMPLATE_LINK=${TEMPLATE_LINK:-https://github.com/raphaelschwinger/research-monorepo-template}
PROJECT_SLUG=$(slugify "$PROJECT_NAME")
YEAR=$(date +%Y)
# shields.io reads `-` as a field separator, so a literal one has to be doubled.
VENUE_BADGE=$(echo "${VENUE:-TBD}" | sed -e 's/-/--/g' -e 's/ /_/g')
LAST_NAME=$(echo "$AUTHOR_NAME" | awk '{print tolower($NF)}' | tr -cd '[:alnum:]')
CITE_KEY="${LAST_NAME:-you}$YEAR$(echo "$PROJECT_SLUG" | cut -d- -f1)"

awk '/PROJECT-README-SKELETON:START/{f=1;next} /PROJECT-README-SKELETON:END/{f=0} f' \
  "$DOC_HANDBOOK" > README.md

sed_i \
  -e "s|{{PROJECT_NAME}}|$PROJECT_NAME|g" \
  -e "s|{{PROJECT_SLUG}}|$PROJECT_SLUG|g" \
  -e "s|{{PAPER_TITLE}}|$PAPER_TITLE|g" \
  -e "s|{{PAPER_SLUG}}|$PAPER_SLUG|g" \
  -e "s|{{STUDY_SLUG}}|$STUDY_SLUG|g" \
  -e "s|{{AUTHOR_NAME}}|$AUTHOR_NAME|g" \
  -e "s|{{AFFILIATION}}|$AFFILIATION|g" \
  -e "s|{{TEMPLATE_URL}}|$TEMPLATE_LINK|g" \
  -e "s|{{VENUE_BADGE}}|$VENUE_BADGE|g" \
  -e "s|{{CITE_KEY}}|$CITE_KEY|g" \
  -e "s|{{YEAR}}|$YEAR|g" \
  README.md

if [ ! -s README.md ]; then
  echo "warning: could not extract the README skeleton — writing a minimal one"
  printf '# %s\n\nSee [docs/documentation/README.md](%s) for how this repository works.\n' \
    "$PROJECT_NAME" "$DOC_HANDBOOK" > README.md
fi

cat > docs/documentation/AGENTS.md <<'EOF'
# Agent instructions

This directory is documentation *about the repository itself*, moved here by
`bootstrap.sh` from the template it was generated from.

- `README.md` here is the template handbook. It is kept **verbatim** so that
  `make template-update` can follow the rename and merge upstream edits to it
  without conflict — do not rewrite it to describe this project. Project-specific
  documentation belongs in the root `README.md` or in `docs/notes/`.
- The authoritative conventions for agents are in the root `AGENTS.md`.
EOF

# --- dev container -----------------------------------------------------------
case "$KEEP_DEVCONTAINER" in
  [yY]*)
    echo
    echo "fetching the dev container submodule ..."
    git submodule update --init --recursive || \
      echo "  warning: could not fetch .devcontainer/base — run 'make devcontainer-init' later"
    # Name the container after the project rather than the template.
    sed_i "s|\"name\": \"research-monorepo\"|\"name\": \"$(slugify "$PROJECT_NAME")\"|" \
      .devcontainer/devcontainer.json 2>/dev/null || true
    ;;
  *)
    echo
    echo "removing the dev container ..."
    git submodule deinit -f .devcontainer/base >/dev/null 2>&1 || true
    git rm -rq --cached .devcontainer/base >/dev/null 2>&1 || true
    rm -rf .devcontainer .git/modules/.devcontainer
    # .gitmodules only ever held this one entry.
    rm -f .gitmodules
    ;;
esac

# --- vendor upstream ---------------------------------------------------------
if [ -n "$VENDOR_URL" ]; then
  echo
  echo "vendoring $VENDOR_URL ..."
  # `git subtree add` refuses a dirty working tree. Bootstrap has already
  # renamed and rewritten files above, so commit them first. Also cover the
  # empty-repo case (subtree needs at least one local commit).
  if [ -n "$(git status --porcelain)" ] || [ -z "$(git log --oneline -1 2>/dev/null)" ]; then
    echo "  committing bootstrap changes (subtree add needs a clean tree)"
    git add -A && git commit -qm "Bootstrap project from research monorepo template"
  fi
  # Deliberately not --squash: squashing collapses upstream history into one
  # opaque commit, which is exactly the ancestry `make vendor-push` needs to
  # send a fix back. Undoing that choice later means rewriting history.
  git subtree add --prefix="code/vendor/$VENDOR_NAME" "$VENDOR_URL" "$VENDOR_REF"
  sed_i '/^# Nothing is vendored yet/d' code/vendor/vendors.yml
  cat >> code/vendor/vendors.yml <<EOF
$VENDOR_NAME:
  url: $VENDOR_URL
  ref: $VENDOR_REF
EOF
fi

# --- regenerate and verify ---------------------------------------------------
echo
echo "regenerating derived files ..."
if command -v uv >/dev/null 2>&1; then
  uv sync
  # Regenerate main.tex from the chosen template. FORCE because the substitution
  # pass above rewrote comments in the example's main.tex, so its recorded hash
  # no longer matches — nothing of yours is lost, the prose is in text.tex.
  make set-template PAPER="$PAPER_SLUG" TEMPLATE="$PAPER_TEMPLATE" FORCE=1
  rm -f "docs/$PAPER_SLUG/main.tex.bak"
  make sync-bib
  make results
  make plots
  make check-generated
else
  echo "  uv not found — run 'make setup && make all' once you have it"
fi

# --- self-destruct -----------------------------------------------------------
rm -f "$0"

cat <<EOF

Done.

  docs/$PAPER_SLUG/          your paper
  code/studies/$STUDY_SLUG/  your first study
  references.bib             the single bibliography
  README.md                  your project README — fill in Description
  docs/documentation/        how this repository works (the template handbook)

Write in docs/$PAPER_SLUG/: metadata.tex, abstract.tex, text.tex.
main.tex is generated from the '$PAPER_TEMPLATE' template — switch it with
  make set-template PAPER=$PAPER_SLUG TEMPLATE=<name>     (make templates to list)

Datasets and checkpoints go in data/ — gitignored, see data/README.md.

Next:
  make all                   results -> figures -> paper
  make check                 what CI checks
  uv run pre-commit install  enable the hooks

To connect the paper to Overleaf, fill in docs/$PAPER_SLUG/.overleaf.yml,
then run: make sync-paper PAPER=$PAPER_SLUG

This project stays connected to the template it came from:
  make template-update       pull in template improvements
  make template-contribute   send a fix back as a PR
See docs/documentation/README.md, "Staying in sync with upstreams".

This script has deleted itself; commit the result when you are happy with it.
EOF
