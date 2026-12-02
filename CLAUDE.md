# RecipeSage for Home Assistant: working rules

A Home Assistant custom integration (`custom_components/recipesage`) for a [RecipeSage](https://github.com/julianpoy/RecipeSage) instance, self-hosted or hosted. Read `docs/ARCHITECTURE.md` before changing anything structural.

Status: phases 1 (connection, card shell), 2 (read-only recipe book), 3 (write gateway, permissions, audit, undo, realtime), 4 (shopping lists), 5 (meal plans) and 6 (hardening: event entities, hosted fixes, icon, security notes) built. Released as 1.0. Requirements are in `docs/REQUIREMENTS.md`, the design and build phases in `docs/ARCHITECTURE.md` and `docs/decisions/`. Don't add features that aren't in the requirements.

## Standing requirements

1. **Talk to RecipeSage only through its public API:** the `/compat/v2` routes described in `<api base>/openapi.json` (the API base is `<host>/api` when self-hosted), plus its realtime websocket. Never call `/trpc`, and never read or write RecipeSage's database.
2. **Data integrity:** edit only what changed and leave everything else intact (recipes, labels, images, shopping-list items the integration didn't create). Detect conflicts, or document the last-write-wins window.
3. **Security:** never store passwords; never log or expose session tokens or credential-bearing URLs such as the websocket URL (nothing at any log level; redact diagnostics). All writes go through the write gateway, which checks permissions and journals the change. Never ask the user to paste secrets into chat.
4. **Generic by default:** no personal hostnames, usernames, list names or recipe names in code, defaults or tests. This is meant for any HA user with a RecipeSage instance.
5. **Not affiliated with RecipeSage.** Don't use RecipeSage's logo or other branding assets (they aren't licensed for reuse). The name may be used to say what the integration connects to.

## Workflow

- Every change reaches `main` through a pull request, never a direct push. Work on a branch, commit as you go with clear messages, push the branch, and open a PR. `main` is protected by the "Protect main" ruleset: the required CI checks (`tests`, `lint`, `hassfest`, `hacs`) must pass and a code owner must approve. Admins can bypass only when merging a PR; the owner admin-merges their own PRs, since they can't approve them. Don't merge with `--admin` (bypassing review) unless the user says so for that PR.
- Record significant design decisions in `docs/decisions/NNNN-title.md`.
- Contributor-facing rules are in `CONTRIBUTING.md`; keep them consistent with this file.
- Docs layout: the README is a short front page (HACS renders it). User reference goes in `docs/usage.md`, design in `docs/ARCHITECTURE.md`.
- Releases come from `main` (see CONTRIBUTING "Releases"). Bump `manifest.json` `version` and `const.VERSION` together. Betas (`X.Y.Zb1`) are GitHub pre-releases, and `release.yml` enforces both rules. Label PRs for the generated release notes (`.github/release.yml`).
- The GitHub account name is going to change: don't hard-code the account name anywhere new; derive it with `gh api user -q .login`.

## Commands

- `./scripts_test.sh [pytest args]`: ruff + tests in a Python 3.14 container.
- `docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest`: HA manifest/translation validation.
- `strings.json` and `translations/en.json` must stay identical (a test checks this).
- `./scripts_frontend.sh`: card lint + tests + build in a Node container (`./scripts_frontend.sh install` to change dependencies). Commit the rebuilt `custom_components/recipesage/www/recipesage-card.js` with any card change; CI checks it matches.
