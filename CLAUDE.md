# RecipeSage for Home Assistant: working rules

A Home Assistant custom integration (`custom_components/recipesage`) for a self-hosted [RecipeSage](https://github.com/julianpoy/RecipeSage-selfhost) instance. Read `docs/ARCHITECTURE.md` before changing anything structural.

Status: scaffold only. Feature requirements are still being written. Don't add features that aren't in the requirements.

## Standing requirements

1. **Talk to RecipeSage only through its public API** (`<base>/api`, OpenAPI at `<base>/api/openapi.json`). Never read or write its database directly.
2. **Data integrity:** edit only what changed and leave everything else intact (recipes, labels, images, shopping-list items the integration didn't create). Detect conflicts, or document the last-write-wins window.
3. **Security:** never log or expose passwords, session tokens or credential-bearing URLs (nothing at INFO or above; redact diagnostics). Never ask the user to paste secrets into chat.
4. **Generic by default:** no personal hostnames, usernames, list names or recipe names in code, defaults or tests. This is meant for any HA user with a RecipeSage instance.
5. **Not affiliated with RecipeSage.** Don't use RecipeSage's logo or other branding assets (they aren't licensed for reuse). The name may be used to say what the integration connects to.

## Workflow

- Every change reaches `main` through a pull request, never a direct push. Work on a branch, commit as you go with clear messages, push the branch, and open a PR. `main` is protected: the required CI checks (`tests`, `lint`, `hassfest`, `hacs`) must pass and a code owner must approve. Don't merge with `--admin` (bypassing review) unless the user says so for that PR.
- Record significant design decisions in `docs/decisions/NNNN-title.md`.
- Contributor-facing rules are in `CONTRIBUTING.md`; keep them consistent with this file.
- Docs layout: the README is a short front page (HACS renders it). User reference goes in `docs/usage.md`, design in `docs/ARCHITECTURE.md`.
- Releases come from `main` (see CONTRIBUTING "Releases"). Bump `manifest.json` `version` and `const.VERSION` together. Betas (`X.Y.Zb1`) are GitHub pre-releases, and `release.yml` enforces both rules. Label PRs for the generated release notes (`.github/release.yml`).
- The GitHub account name is going to change: don't hard-code the account name anywhere new; derive it with `gh api user -q .login`.

## Commands

- `./scripts_test.sh [pytest args]`: ruff + tests in a Python 3.14 container.
- `docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest`: HA manifest/translation validation.
- `strings.json` and `translations/en.json` must stay identical (a test checks this).
