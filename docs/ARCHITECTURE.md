# Architecture

This is the design for the features in [REQUIREMENTS.md](REQUIREMENTS.md). All six phases are built: the API client, config flow, session coordinator, diagnostics, the card shell, the read-only recipe book (pick lists, `get_recipe` and `search_recipes`, the card's recipes view), and the write-safety layer (write gateway, permissions, audit journal, undo, realtime listener). Phase 4 adds shopping lists (to-do entities, services, the card's shopping list view, external-change events), and phase 5 meal plans (read-only calendar entities, services, the card's meal plan view; see [0006](decisions/0006-meal-plans.md)). Phase 6 adds the change event entities, hosted-service fixes, the icon and security notes ([0007](decisions/0007-change-events-and-hosted.md)). Decisions with lasting consequences are recorded in [decisions/](decisions/).

## Ground rules

- **API only.** The integration talks to RecipeSage only through its public HTTP API and its realtime websocket. It never touches RecipeSage's database. ([0002](decisions/0002-api-surface.md))
- **Any instance.** The user supplies the instance URL, so this works for self-hosted RecipeSage and for the hosted service. Nothing is hard-coded except the hosted defaults, which are public.
- **Least change.** A write sends only the fields that changed and touches only the items it was asked to. ([0003](decisions/0003-write-gateway.md))
- **No secrets leave the integration.** Passwords are never stored. The session token never appears in logs, diagnostics, events, entity attributes or the browser. ([0001](decisions/0001-auth-and-token-storage.md))
- **Read-only recipes.** The integration has no code path that creates, edits or deletes recipes, shopping lists or meal plans. It only changes items inside existing lists and plans.

## RecipeSage API in brief

| | Self-hosted | Hosted |
|---|---|---|
| API base | `<host>/api` | `https://api.recipesage.com` |
| OpenAPI spec | `<base>/openapi.json` | same |
| Realtime websocket | `wss://<host>/grip/ws` | `wss://grip.recipesage.com/ws` |
| Rate limits | off by default | on (per IP) |

- The integration uses only the REST routes under `<base>/compat/v2/...` that the OpenAPI spec documents. The `/trpc` routes are internal to RecipeSage's apps.
- **Auth:** an email and password login returns a session token. The token lasts 60 days, every request extends it, and it is sent as `Authorization: Bearer`. The websocket takes the token as a `?token=` query parameter.
- **Realtime:** the websocket sends `shoppinglist:updated` and `mealplan:updated` with the list or plan ID and the `reference` the change was made under. The integration refetches on each message.
- Endpoint details are in the decision records and in the code's API client.

## Components

```
custom_components/recipesage/
  api.py            RecipeSage HTTP client: typed results, error mapping, 429 backoff, redaction
  config_flow.py    setup, re-auth and options (accounts, labels/friends, permissions)
  coordinator.py    per-account session and recipe book (recipes, labels, friends)
  lists.py          shared base for the shopping list and meal plan coordinators
  shopping.py       shopping lists and their items
  meal_plans.py     meal plans and their items (within a date window)
  realtime.py       websocket listener: reconnect with jitter, echo suppression, polling fallback
  gateway.py        the single write path (permission → conflict check → write → journal → event)
  permissions.py    per-HA-user allowlist
  audit.py          persistent journal (audit log + undo data), logbook entries
  select.py         recipe pick lists
  todo.py           one to-do entity per shopping list
  calendar.py       one read-only calendar entity per meal plan
  event.py          one event entity per shopping list and meal plan, firing on changes
  services.py       services (with responses where they return data)
  websocket_api.py  `recipesage/...` commands the card uses
  diagnostics.py    redacted diagnostics
  www/              built Lovelace card (committed)
frontend/           card source (TypeScript + Lit)
```

### Accounts and config entries (phase 1)

There is one config entry per RecipeSage account, with the unique ID `<host>:<userId>`. A household with several RecipeSage accounts adds each one. That is also how "who added this" works on a shared dashboard: the card and services take an optional `account` to act as.

RecipeSage records who **created** a shopping list or meal plan item, but not who last **edited** it. The integration records which HA user made each change in its own journal and shows it in the card and entity attributes. That attribution exists only in Home Assistant.

### Reading data (phases 2, 4, 5)

- A coordinator per account holds:
  - recipe summaries (own and friends', paged);
  - labels and friends;
  - shopping lists and their items;
  - meal plans and their items, fetched by date range.
- Realtime messages trigger a refetch of only the affected list or plan.
- Polling covers the gaps: a short interval while the websocket is down, a long one for recipes.

| Requirement | HA surface |
|---|---|
| Recipe lists and friends' recipes as pick lists | `select` entities: all my recipes, chosen labels, chosen friends |
| Ingredients and directions | `recipesage.get_recipe` service response, card detail view |
| Shopping lists | `todo` entity per list, card list view |
| Meal plans | read-only `calendar` entity per plan (all-day events), card week view, services for changes ([0006](decisions/0006-meal-plans.md)) |

Friends' recipes are visible only as far as each friend's RecipeSage sharing settings allow.

### Writing data (phases 3–5)

Every write goes through `WriteGateway`, whatever started it: a service call, a to-do or calendar entity, or the card. For each write it:

1. **Permission:** checks that the HA user in the call's context is allowed to make this kind of change ([0004](decisions/0004-permissions-audit-undo.md)).
2. **Conflict check:** refetches the target and compares its `updatedAt` with the version the caller acted on. If it changed, the write is refused and the caller sees the current state.
3. **Write:** sends the smallest API call that does the job, tagged with a fresh `reference` UUID.
4. **Journal:** records the before and after state, the HA user and the account. This is the audit log and the undo data.
5. **Event:** fires `recipesage_shopping_list_changed` or `recipesage_meal_plan_changed` with the diff and `origin: ha`.

Changes made elsewhere (the RecipeSage app, another account) arrive over the websocket. They fire the same events with `origin: external`. Messages carrying a `reference` the integration just used are treated as echoes of its own writes.

#### Last-write-wins windows

- **Shopping list items:** the API's update is partial, so only the changed fields are sent. Between the conflict check and the write (one round trip) another client can still change the same item. If that happens, each field ends up with whichever write arrived last.
- **Meal plan items:** the API's update replaces every field. The integration fills in the unchanged fields from the refetch it just did, so the window is the same single round trip. But a change made in that window to a field the integration didn't mean to touch is overwritten.

### Features that exist only in Home Assistant

The [requirements](REQUIREMENTS.md) allow features the API can't support, if they are documented. These live only in HA and don't show in RecipeSage's own apps:

- the last-editor attribution described above;
- manual ordering of shopping list items (the to-do entity's move action);
- ordering of meal plan items within one day and meal (RecipeSage sorts by date and meal only);
- the audit log and undo.

### Card (phase 1 onward)

A custom Lovelace card ([0005](decisions/0005-card-delivery.md)):

- Source is in `frontend/`. It builds to `custom_components/recipesage/www/recipesage-card.js`, and the integration serves that file itself.
- It talks only to the integration's `recipesage/...` websocket commands, never to RecipeSage directly. Those commands go through the same permission checks and write gateway as everything else.
- It uses Home Assistant's theme variables and no RecipeSage branding.
- There is one card type. Each card picks a `view` (recipes, shopping list or meal plan) in the card editor. Add one card per view to put, say, a meal plan next to a shopping list.

### Automations (phases 3–5)

- **Triggers:** the event entities ("<list> changes", firing "changed in Home Assistant" or "changed elsewhere"), the change events on the bus, or the state of the to-do and calendar entities. Event entities replace the planned device trigger ([0007](decisions/0007-change-events-and-hosted.md)).
- **Actions:** the services for adding, checking, editing and removing shopping list items, and for adding, moving or editing, reordering and removing meal plan items.
- Calls that come from automations carry no HA user. Whether they are allowed is a separate permission option.

## Security summary

| Risk | Mitigation |
|---|---|
| Stored credentials | Only the session token is stored (in the config entry), never the password. Re-auth asks for the password again. |
| Token leakage | The token is redacted in the client, logs, exceptions and diagnostics. The websocket URL (which carries it) is always redacted. The token never goes to the browser. |
| Unwanted writes | Per-user allowlist, plus an option for automations. No recipe or list/plan create/delete code exists. |
| Lost or clobbered data | Partial writes, conflict checks, the journal, and undo. |
| Recipe IDs work as read links (`getRecipe` doesn't check access) | Recipe IDs appear in entity attributes, which every HA user can read. Those users can already read the same recipes through HA, so this adds no access inside HA. `usage.md` will warn against posting IDs outside it. |
| Meal plan iCal feed needs no login | Never used or linked. |
