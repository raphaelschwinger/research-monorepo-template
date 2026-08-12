# Vendored upstream templates

Upstream ML templates are vendored here as **git subtrees**, so their fixes can
be pulled in over time instead of being forked once and forgotten — and so that
a fix of yours can travel back out.

```bash
make vendor-add NAME=lightning-hydra URL=https://github.com/<org>/<repo>.git
uv sync                     # it is now a uv workspace member

make vendor-update NAME=lightning-hydra          # refresh from upstream
make vendor-push   NAME=lightning-hydra BRANCH=fix-seed   # send a fix back
```

`vendors.yml` records the URL and branch of each vendored tree, which is why
`update` and `push` need only `NAME=`. It lives *beside* the subtree directories,
never inside one, so it is not part of any prefix and never travels upstream.
`make vendor-add` writes it; do not edit it by hand.

## Why no `--squash`

`git subtree add --squash` collapses upstream history into one opaque commit. It
reads as tidier and it quietly forecloses `vendor-push`: the ancestry it discards
is exactly what `git subtree split` needs to produce a patch series. Undoing that
choice later means rewriting history, so none of the commands here pass it.
`tools/sync_paper.py` avoids it for the Overleaf satellite for the same reason.

Candidates, depending on what the project needs:

| Template | Stack |
|---|---|
| `yet-another-lightning-hydra-template` | PyTorch Lightning + Hydra |
| `torchrl-hydra-template` | TorchRL + Hydra |
| `stable-pretraining` | self-supervised pretraining (also installable as a package) |
| `stable-worldmodel` | world-model research: Gymnasium envs + Hydra, builds on `stable-pretraining` (also installable as a package) |

## Rules

- **Do not edit anything under `code/vendor/` for this project's sake.** Such
  changes are lost on the next `make vendor-update`, and they turn every update
  into a merge conflict. Layer your own code in `code/src/research/` instead.
- **A fix that genuinely belongs upstream is the exception** — but commit it
  *alone*, touching nothing outside `code/vendor/<name>/`. `vendor-push` splits
  the history by prefix, so a commit that also changes `code/src/research/`
  cannot be sent anywhere. Expect to push to your own fork and open a PR:
  you will not have write access to someone else's template, and the command
  prints that variant when the push is rejected.
- Vendored trees are excluded from ruff (`extend-exclude` in the root
  `pyproject.toml`) — upstream style is not ours to enforce.
- A vendored template brings its own `pyproject.toml`. It joins the single uv
  workspace as a member, so its dependencies resolve into the shared lockfile.
  If upstream pins something incompatible, that surfaces at `uv sync` time —
  which is the point of one lockfile.

## If you would rather just depend on it

Some upstream projects (e.g. `stable-pretraining`, `stable-worldmodel`) are
published to PyPI. If you
only need their library and not their scaffolding, adding them to
`code/pyproject.toml` as an ordinary dependency is simpler than vendoring, and
leaves nothing to update by hand.
