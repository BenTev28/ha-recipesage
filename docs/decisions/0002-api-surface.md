# 0002: Which RecipeSage API to use

Status: accepted (2026-12-01)

## Context

RecipeSage exposes two HTTP surfaces:

- **tRPC** (`/trpc/...`): the internal wire format of RecipeSage's own apps.
- **REST** (`/compat/v2/<router>/<procedure>`): generated from the same procedures. It is described in `/openapi.json`, whose title calls it the "public REST surface".

The API base differs between self-hosted (`<host>/api`) and hosted (`https://api.recipesage.com`). There is no version or capability endpoint: self-hosted reports its version as `selfhost`.

## Decision

- Use only `/compat/v2` routes that appear in `/openapi.json`. Never call `/trpc`.
- **Find the API base** by fetching the spec from the URL the user entered. Try `<url>/api/openapi.json` first, then `<url>/openapi.json`, and keep the one that answers with a RecipeSage spec.
- **Derive the websocket URL:**
  - self-hosted: `wss://<host>/grip/ws`;
  - hosted base: `wss://grip.recipesage.com/ws`;
  - the options flow can override it for unusual reverse-proxy setups.
- **Feature detection:** at setup, read the spec's paths and enable a feature only if the routes it needs exist. Log at WARNING if a feature is missing, without the URL.
- Write the HTTP client in this repo (`api.py`) on HA's shared aiohttp session, rather than adding a PyPI dependency. Split it out if it grows enough to be useful elsewhere.
- On HTTP 429, wait for `Retry-After` (or exponential backoff if it's missing) and mark the coordinator as temporarily unavailable. Don't retry logins automatically: hosted blocks for 15 minutes after 10 attempts.

## Consequences

- RecipeSage doesn't promise that `/compat/v2` is stable, though the name suggests it's meant to be. Feature detection means a changed route switches off one feature instead of breaking setup.
- Supporting both hosted and self-hosted costs only the URL probing above.
