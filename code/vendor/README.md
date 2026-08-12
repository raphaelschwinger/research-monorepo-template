# Vendored upstream templates

Upstream ML templates are vendored here as **git subtrees**, so their fixes can
be pulled in over time instead of being forked once and forgotten.

```bash
make vendor-add NAME=lightning-hydra URL=https://github.com/<org>/<repo>.git
uv sync                     # it is now a uv workspace member

make vendor-update NAME=lightning-hydra URL=https://github.com/<org>/<repo>.git
```

Candidates, depending on what the project needs:

| Template | Stack |
|---|---|
| `yet-another-lightning-hydra-template` | PyTorch Lightning + Hydra |
| `torchrl-hydra-template` | TorchRL + Hydra |
| `stable-pretraining` | self-supervised pretraining (also installable as a package) |
| `stable-worldmodel` | world-model research: Gymnasium envs + Hydra, builds on `stable-pretraining` (also installable as a package) |

## Rules

- **Do not edit anything under `code/vendor/`.** Changes are lost on the next
  `make vendor-update`, and they turn every update into a merge conflict.
  Layer your own code in `code/src/research/` instead.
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
