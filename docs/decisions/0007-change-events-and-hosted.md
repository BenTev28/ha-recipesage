# 0007: Event entities for changes, and following redirects

Status: accepted (2026-12-02)

## Context

**Triggers.** [ARCHITECTURE.md](../ARCHITECTURE.md) planned a device trigger that wraps the `recipesage_*_changed` bus events, so automations could pick "shopping list changed" in the UI instead of typing an event name. Home Assistant now steers integrations away from device triggers for this. Several core integrations have deprecated theirs in favour of **event entities**, which:
- show up in the automation editor like any other entity;
- record each firing in history and the logbook;
- don't depend on device IDs, which change if a device is removed and added again.

**Hosted service.** Phase 6 checked the hosted service, recipesage.com, without signing in:
- `https://api.recipesage.com` serves the API both at its root and under `/api`.
- `https://recipesage.com/api/...` redirects to `https://api.recipesage.com/api/...`.

API discovery followed that redirect when reading the spec, but then stored the address the user typed. Later requests would hit the redirect again:
- a redirected POST, such as sign-in, turns into a GET and fails;
- the realtime address would have been derived from `recipesage.com`, not the hosted realtime server.

A self-hosted reverse proxy that redirects http to https has the same problem.

## Decision

- **Event entities instead of a device trigger.**
  - Each shopping list and meal plan gets an event entity, "<name> changes".
  - Its event types are `changed_in_home_assistant` and `changed_elsewhere`.
  - Its attributes give a short summary: the action, the change history ID, and up to 20 titles each of added, removed and changed items. They're recorded with every firing, so they're kept short.
  - The full change, with before and after fields, stays in the `recipesage_shopping_list_changed` and `recipesage_meal_plan_changed` bus events.
- **Discovery keeps the address the spec was actually served from.**
  - A redirect from https to http is refused, so a password is never sent unencrypted when the user asked for https.
  - A redirect to an address carrying credentials is refused too.
- No other hosted-specific handling is needed:
  - the hosted realtime server (`grip.recipesage.com`) is already chosen from the API host;
  - rate limiting (HTTP 429) is already handled everywhere: setup and refreshes retry later, writes report the error, and sign-in says to wait.

## Consequences

- There's no `device_trigger.py`. Automations use the event entities, the bus events, or entity state.
- Users of the hosted service can enter `recipesage.com` or `https://api.recipesage.com`.
- Signing in to the hosted service hasn't been tested yet, because the project has no hosted test account. The checks above used only the public, unauthenticated endpoints.
