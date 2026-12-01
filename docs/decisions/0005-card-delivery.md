# 0005: Delivering the custom card

Status: accepted (2026-12-01)

## Context

The requirements put recipes, shopping lists and meal plans on dashboards. Built-in cards cover to-do lists and calendars, but there's no recipe browser and no week grid, so the project ships a custom Lovelace card from the start. HACS installs an integration repo as one package, and most HA users don't have Node.

## Decision

- **Source:** TypeScript and Lit in `frontend/`, bundled with Rollup into a single file, `custom_components/recipesage/www/recipesage-card.js`. The bundle is **committed**, so HACS and manual installs work without a build step.
- **Serving:** the integration serves the file itself with `hass.http.async_register_static_paths`, and adds it to every dashboard with `frontend.add_extra_js_url`. The URL carries the integration version, so browsers pick up updates. Users don't add a dashboard resource by hand.
- **Data:** the card only uses the integration's `recipesage/...` websocket commands. It never calls RecipeSage, never sees the token, and its writes go through the same gateway and permissions as everything else.
- **Look:** HA theme variables, a visual card editor, and no RecipeSage logo or branding.
- **CI:** a `frontend` job runs `npm ci`, lint, tests and the build, then fails if the committed bundle differs from the fresh build.

## Consequences

- PRs that touch the card must include the rebuilt bundle.
- The `frontend` job only blocks merges once it's added to `main`'s required checks, which a maintainer does in the repo settings.
- Dependabot needs an `npm` entry for `frontend/`.
