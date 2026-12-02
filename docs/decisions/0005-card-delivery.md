# 0005: Delivering the custom card

Status: accepted (2026-12-01; card views added 2026-12-01)

## Context

The requirements put recipes, shopping lists and meal plans on dashboards. Built-in cards cover to-do lists and calendars, but there's no recipe browser and no week grid, so the project ships a custom Lovelace card from the start. HACS installs an integration repo as one package, and most HA users don't have Node.

## Decision

- **Source:** TypeScript and Lit in `frontend/`, bundled with Rollup into a single file, `custom_components/recipesage/www/recipesage-card.js`. The bundle is **committed**, so HACS and manual installs work without a build step.
- **Serving:** the integration serves the file itself with `hass.http.async_register_static_paths`, and adds it to every dashboard with `frontend.add_extra_js_url`. The URL carries the integration version, so browsers pick up updates. Users don't add a dashboard resource by hand.
- **Data:** the card only uses the integration's `recipesage/...` websocket commands. It never calls RecipeSage, never sees the token, and its writes go through the same gateway and permissions as everything else.
- **Look:** HA theme variables, a visual card editor, and no RecipeSage logo or branding.
- **One card, several views:** there is a single card type (`custom:recipesage-card`). Each card's `view` setting chooses what it shows: `recipes`, `shopping_list` or `meal_plan`.
  - The view is chosen in the card editor (dashboard edit mode), not switched while viewing.
  - Each card instance has its own settings (view, account, list or plan, filters), so a dashboard can put a meal plan card next to a shopping list card.
  - Cards don't share state, except through the integration: a change made in one card reaches another through the same events and coordinator refresh as any other change.
  - A card without a `view` shows the account overview (the phase 1 behaviour).
- **CI:** a `frontend` job runs `npm ci`, lint, tests and the build, then fails if the committed bundle differs from the fresh build.

## Consequences

- PRs that touch the card must include the rebuilt bundle.
- The `frontend` job only blocks merges once it's added to `main`'s required checks, which a maintainer does in the repo settings.
- Dependabot needs an `npm` entry for `frontend/`.

## Update (phase 4, 2026-12-02): dashboard resource instead of the start page

`add_extra_js_url` puts the card in HA's start page. Browsers' service workers cache that page, so after installing or upgrading, the card stayed missing or stale until the cache cleared. Testing found this every time the version changed.

The integration now registers the card as a **dashboard resource** (`/recipesage/recipesage-card.js?v=<version>`, type module):
- It adds the resource on startup, updates its version, removes duplicates, and leaves other resources alone.
- It removes the resource when the last RecipeSage account is removed.
- Dashboards fetch resources each time they load, so upgrades take effect on the next reload.
- Dashboards with YAML-managed resources can't be written to. For those, the start-page method is still the fallback, and `docs/usage.md` explains adding the resource by hand.

This is a change to the user's dashboard configuration that the integration makes on its own. It's limited to that one entry, which the integration owns and cleans up.
