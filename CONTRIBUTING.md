# Contributing to RecipeSage for Home Assistant

Thanks for helping! This project is small and maintained in spare time, so please open an issue to discuss bigger changes before you start.

Read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) before changing anything structural. Recorded decisions are in [docs/decisions/](docs/decisions/), and the feature requirements in [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md). Don't add features the requirements don't cover without discussing them in an issue first.

## Branches and pull requests

- `main` is always releasable and is protected by the "Protect main" ruleset: every change goes through a pull request, with no direct pushes, force-pushes or deletion. CI (tests, lint, hassfest, HACS validation) must pass, and a code owner must approve, before a change merges. Repository admins can bypass the approval, but only when merging a pull request; that's how the sole code owner merges their own work.
- Work on a branch and open a pull request against `main`:
  - fork the repo if you aren't a collaborator
  - name branches `fix/…`, `feat/…` or `docs/…`
- Keep pull requests focused, and fill in the checklist in the PR template.
- Pull requests are squash-merged. Write the PR title as the commit message you'd want in history.

## Development setup

You need Docker. The test script runs everything in a Python 3.14 container:

```bash
./scripts_test.sh                      # ruff lint + format check + full test suite
./scripts_test.sh tests/test_init.py   # a subset
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest
```

The Lovelace card's source is in `frontend/` (TypeScript and Lit). Build and test it in a Node container:

```bash
./scripts_frontend.sh           # npm ci, lint, tests, build
./scripts_frontend.sh install   # after changing frontend/package.json
```

Commit the rebuilt `custom_components/recipesage/www/recipesage-card.js` with any card change; CI checks that it matches the source.

To try it in Home Assistant, copy `custom_components/recipesage` into your config's `custom_components/` folder and restart.

Test against your own RecipeSage: a self-hosted instance (see [RecipeSage-selfhost](https://github.com/julianpoy/RecipeSage-selfhost)) or a hosted account. Don't commit its address, account details or recipe content.

## Labels

Label pull requests so the release notes sort themselves: `bug`, `enhancement`, `documentation` or `breaking change`. `skip-changelog` leaves a PR out of the notes.

## Releases (maintainers)

Releases are cut from `main`; there are no release branches. Versions follow `MAJOR.MINOR.PATCH`, with betas as `X.Y.Zb1`, `b2`, …

1. Set `version` in `custom_components/recipesage/manifest.json` and `VERSION` in `const.py` to the same value, through a pull request.
2. Publish a GitHub release from `main` tagged `vX.Y.Z`. Mark betas as pre-releases. The `Release` workflow checks both.
3. Use GitHub's generated release notes.
