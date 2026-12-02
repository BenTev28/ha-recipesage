# Using the RecipeSage integration

## Install

In HACS, add this repository as a custom repository (category: Integration), install **RecipeSage**, and restart Home Assistant.

To install by hand, copy `custom_components/recipesage` into your Home Assistant `config/custom_components/` folder and restart.

## Connect an account

1. Go to **Settings → Devices & services → Add integration** and choose **RecipeSage**.
2. Enter:
   - **RecipeSage address:** the address you open RecipeSage at.
     - Self-hosted: your instance's address, such as `https://recipes.example.com`. The integration finds the API under `/api` itself.
     - Hosted service: `recipesage.com` (or `https://api.recipesage.com`).
   - **Email** and **password** for the RecipeSage account.
   - **Verify SSL certificate:** leave this on unless your instance uses a self-signed certificate.
3. The entry is named after the account's RecipeSage profile name. You can rename it.

Add the integration again for each RecipeSage account you want to connect, for example one per household member.

### What is stored

- Your password is used once to sign in and is **not stored**.
- The integration keeps the session token RecipeSage gives it, the account's email (needed to sign in again), the address, and the account ID.
- The token stays valid as long as Home Assistant keeps using it. It expires only after 60 days without use. If it does expire, Home Assistant asks you to sign in again.
- Removing the integration signs that session out of RecipeSage.
- Changing your RecipeSage password also ends the session, and Home Assistant then asks you to sign in again.

### Accounts that sign in with Google or Apple

RecipeSage's API only accepts email and password sign-in. If your account was created with Google or Apple, set a password in RecipeSage first.

## Recipe pick lists

Each account gets a **Recipes** pick list (a `select` entity), with all its recipes in the main folder by title. Use it on dashboards, or in automations and scripts ("what's for dinner").

- To add more pick lists, go to **Settings → Devices & services → RecipeSage → Configure** and choose:
  - **Labels:** one pick list per label, holding the recipes with that label;
  - **Friends:** one pick list per RecipeSage friend, holding the recipes they share with you. RecipeSage only shows what each friend's sharing settings allow.
- Choosing a recipe in a pick list only changes it in Home Assistant; nothing is written to RecipeSage. The chosen recipe's ID is in the entity's `recipe_id` attribute.
- Recipes with the same title appear as "Bread", "Bread (2)" and so on.
- Lists are refreshed every hour, and when the integration reloads.
- A pick list offers at most 1,000 recipes (the first 1,000 by title), and logs a warning if it had to cut the list short. Use label pick lists for very large collections.

## Services

Both services are read-only and return data to the caller (`response_variable` in scripts and automations). If more than one RecipeSage account is set up, pass `config_entry_id` to choose one.

### `recipesage.get_recipe`

Returns one recipe. Pass either `recipe_id`, or a pick list as `entity_id` to get the recipe chosen in it.

```yaml
action: recipesage.get_recipe
data:
  entity_id: select.my_account_recipes
response_variable: recipe
```

The response has `title`, `description`, `servings`, `active_time`, `total_time`, `ingredients` and `instructions` (each a list of lines), `notes`, `labels`, `owner_name`, `rating`, `source` and `source_url`. A line like `[Sauce]` in ingredients or instructions is a section header, as in RecipeSage.

### `recipesage.search_recipes`

Uses RecipeSage's own search, which looks at titles, ingredients, directions and more. Pass `query`, and optionally `label` or `friend` (a friend's name or ID, to search what they share with you). It returns `recipes`: a list of `id`, `title`, `labels`, `owner_name` and `rating`.

### About recipe IDs

RecipeSage lets anyone who has a recipe's ID read that recipe. The integration shows IDs in pick list attributes and service responses, inside Home Assistant only. Don't post them anywhere public.

## Shopping lists

Each shopping list the account can see, its own or one shared with it, becomes a **to-do list** entity (for example `todo.my_account_groceries`). It works with Home Assistant's to-do card, the to-do dashboard, voice, and the `todo.*` actions.

- **Changes go through the safety layer:** adding, checking off, renaming and removing items, from the to-do card, `todo.*` actions or this integration's own services. So [who can make changes](#who-can-make-changes), conflict checks, the [change history and undo](#change-history-and-undo) all apply.
- **Item details:** each item's description shows its category, who added it in RecipeSage, and who last changed it in Home Assistant. The last part exists only in Home Assistant: RecipeSage doesn't record who edited an item.
- **Reordering items** (dragging in the to-do card) is kept only in Home Assistant. RecipeSage has no item order and sorts by category itself.
- **Live updates:** changes made in RecipeSage's apps show up within seconds and fire a `recipesage_shopping_list_changed` event with `origin: external`. If the live connection drops, the integration checks every 2 minutes until it's back, then every 30 minutes.
- Shopping lists themselves can't be created or deleted from Home Assistant.

### Shopping list services

These target a shopping list's to-do entity. Items can be named by title (any letter case) or ID. A title picks one matching item, preferring unchecked ones when checking off. Each returns the change's `journal_id`, which you can pass to `recipesage.undo`.

| Action | Does |
|---|---|
| `recipesage.add_shopping_items` | Adds `items`: names, or `{title, category}` objects. Also returns the new items' IDs. Without a category, RecipeSage picks one. |
| `recipesage.check_shopping_items` | Checks off `items` (or unchecks them, with `checked: false`) |
| `recipesage.update_shopping_item` | Changes one `item`'s `title`, `completed` or `category`; only what you give changes |
| `recipesage.delete_shopping_items` | Removes `items`, and every checked item if `checked: true` |

```yaml
action: recipesage.add_shopping_items
target:
  entity_id: todo.my_account_groceries
data:
  items:
    - Milk
    - title: Basil
      category: Produce
```

## Meal plans

Each meal plan the account can see, its own or one shared with it, becomes a **calendar** entity (for example `calendar.my_account_dinners`). Every item is an all-day event titled with its meal, such as "Dinner: Lentil soup". The event description shows the item's notes, its recipe, who added it in RecipeSage, and who last changed it in Home Assistant.

- **The calendar is read-only.** Home Assistant's calendar panel doesn't tell integrations which user is making a change, so the integration couldn't check [who can make changes](#who-can-make-changes) or record it in the [change history](#change-history-and-undo). Change meal plans with [the card](#the-card) or the services below instead.
- **Which dates:** the integration keeps items from about six months back to a year ahead. The calendar fetches older or later dates from RecipeSage when you look at them.
- **Order within a meal** (from the card or `reorder_meal_plan_items`) is kept only in Home Assistant. RecipeSage sorts a day by meal only. Reordering isn't in the change history and can't be undone. Items never reordered sort by title.
- **Live updates:** changes made in RecipeSage's apps show up within seconds and fire a `recipesage_meal_plan_changed` event with `origin: external`.
- Meal plans themselves can't be created or deleted from Home Assistant.

### Meal plan services

These target a meal plan's calendar entity. Each change (except reordering) returns its `journal_id`, which you can pass to `recipesage.undo`.

| Action | Does |
|---|---|
| `recipesage.add_meal_plan_item` | Adds an item on `date` at `meal`: a `recipe` (one of your recipes, by title or ID), a `title`, or both, with optional `notes`. Without a title, the recipe's title is used. Also returns the new item's ID. |
| `recipesage.update_meal_plan_item` | Changes one `item`: moves it to another `date` or `meal`, or changes its `title` or `notes`. Only what you give changes. |
| `recipesage.delete_meal_plan_items` | Removes `items`. Give `date` to only remove items on that day. |
| `recipesage.reorder_meal_plan_items` | Puts `items` first, in that order, within one `date` and `meal`. Others in that meal follow. |

- **Meals** must be one of the plan's meals, in any letter case. The calendar's `meals` attribute lists them: by default breakfast, lunch, dinner, snacks and other.
- **Items** are named by title (any letter case) or ID. The same title can be on several days, so a title picks the nearest upcoming item, today or later, then the most recent past one. To pick another, give `item_date` (when updating) or `date` (when removing).
- **Recipes** named by title must be unique in your recipe book. If two recipes share a title, use the ID.

```yaml
action: recipesage.add_meal_plan_item
target:
  entity_id: calendar.my_account_dinners
data:
  date: "2026-12-04"
  meal: dinner
  recipe: Lentil soup
```

```yaml
action: recipesage.update_meal_plan_item
target:
  entity_id: calendar.my_account_dinners
data:
  item: Leftovers
  date: "2026-12-05"
  meal: lunch
```

## Who can make changes

Shopping list and meal plan changes made through Home Assistant are limited to the users you choose. Set this in **Settings → Devices & services → RecipeSage → Configure → Who can make changes**:

- **Can change shopping lists** and **Can change meal plans:** the Home Assistant users allowed to make each kind of change.
  - Until you save this form, only administrators can.
  - After you save it, only the users you ticked can, administrators included.
- **Allow automations and scripts:** whether changes started by automations and scripts are allowed. These don't run as any user. It's on by default.

These limits apply only to changes made through Home Assistant. Anyone with the RecipeSage login can still change anything in RecipeSage's own apps. Any Home Assistant administrator can change these settings.

## Change history and undo

Every change made through Home Assistant is recorded: who made it, when, and the items before and after. Refused changes (no permission, or a conflict) are recorded too.

- Set how much history to keep in **Configure → Change history**. The defaults are 1,000 changes and 90 days. Undo only works for changes still in the history.
- `recipesage.get_audit_log` returns recent changes, newest first. You can pass `limit`, and `kind` (`shopping_list` or `meal_plan`).
- `recipesage.undo` undoes a change: pass `journal_id` from the history, or leave it empty to undo your own most recent change.
  - **Refused if the items have changed since,** in Home Assistant or in RecipeSage. It never overwrites someone else's newer edit.
  - **Deleted items come back with new IDs.** Their creator in RecipeSage becomes the account Home Assistant uses.
  - **Categories:** RecipeSage can't clear a shopping item's category. If a change gave an item a category it didn't have, undo leaves that category in place.
  - **Limits:** an undo can't itself be undone, and meal plan items more than 180 days in the past can't be undone.
- Changes also appear in the **Logbook**.
- The history is stored in Home Assistant (`.storage/recipesage.audit.<entry id>`) and removed when you remove the account. It doesn't contain your password or session token.

## Change events

Each shopping list and meal plan has an **event entity**, such as `event.my_account_groceries_changes`. It fires on every change to that list or plan, with one of two event types:

- **Changed in Home Assistant** (`changed_in_home_assistant`)
- **Changed elsewhere** (`changed_elsewhere`), in RecipeSage's own apps

This is the easiest way to start an automation from the UI: choose the entity as the trigger, then the event type. Its attributes say what happened: `action`, `journal_id`, and the titles of the `added`, `removed` and `changed` items (up to 20 each).

```yaml
triggers:
  - trigger: state
    entity_id: event.my_account_groceries_changes
    attribute: event_type
    to: changed_elsewhere
```

For every detail of a change, use the bus events instead: `recipesage_shopping_list_changed` and `recipesage_meal_plan_changed`. Their data has:

| Field | Meaning |
|---|---|
| `config_entry_id` | The RecipeSage account |
| `container_id` | The shopping list or meal plan |
| `origin` | `ha` for a change made through Home Assistant, `external` for one made elsewhere |
| `action` | `add`, `update`, `delete` or `undo` (and `sync` for external changes) |
| `added`, `removed` | Items, with their fields |
| `changed` | Items with `before` and `after` fields |
| `journal_id` | The change history entry (for changes made through Home Assistant) |

The integration keeps a live connection to RecipeSage, so changes made elsewhere are noticed within seconds. Both shopping lists and meal plans fire external-change events.

## Conflicts and last-write-wins

Before changing an item, the integration reads it again. If it changed since you (or the card) last saw it, the change is refused. A small window remains between that check and the write, about one round trip:

- **Shopping list items:** only the fields being changed are sent. A simultaneous edit to a different field is kept; one to the same field is overwritten by whichever write arrives last.
- **Meal plan items:** RecipeSage replaces the whole item. A simultaneous edit to any field of the same item can be overwritten.

## The card

The integration adds the card to your dashboards itself: it appears in **Settings → Dashboards → ⋮ → Resources** as `/recipesage/recipesage-card.js`. It keeps that entry's version up to date and removes it when you remove the last RecipeSage account. In a dashboard, choose **Add card → By card → RecipeSage**.

If your dashboard resources are managed in YAML (`lovelace: resource_mode: yaml`), the integration can't add the entry. Add it yourself as a JavaScript module with the URL `/recipesage/recipesage-card.js`. Add a `?v=<version>` to the URL after upgrades, so browsers fetch the new card.

Each card shows one **view**, chosen in the card editor. Add one card per view to put views side by side.

| View | Shows | Settings |
|---|---|---|
| Connected accounts (default) | Each account and whether it's working | Title |
| Recipes | Your recipes, or a friend's shared ones. Filter by label, search titles, and open a recipe to read its ingredients and directions. In an open recipe, **Add to shopping list** turns the ingredients into tick boxes: tick the ones you need, edit any line (to drop a quantity, say), and add them all in one go, linked to the recipe. **Add to meal plan** adds the recipe on a day and meal you pick. Both offer **Undo**. | Title, account, a label to start filtered to, and the shopping list and meal plan those two buttons start on |
| Shopping list | One list, grouped by category. Check items off, rename (✎ or double-click), remove, add, and "Remove checked". After each change an **Undo** button shows for a few seconds. If the list is shared with more than one connected account, an **Acting as** picker chooses which account makes the change. | Title, which list, show checked items |
| Meal plan | Several days of one plan, grouped by meal, with ‹ › to page and **Today** to come back. Add with **+** (type a recipe's title to link it, or any dish). Drag an item to another day or meal, or onto another item in the same meal to put it before that one. ↑ ↓ also reorder. ✎ (or double-click) edits the title, date, meal and notes; × removes. **Undo** and **Acting as** work as in the shopping list. Dragging needs a mouse; on touch screens, use ✎ and ↑ ↓. | Title, which plan, days to show (default 7), start at the beginning of the week or today |

In YAML:

```yaml
type: custom:recipesage-card
view: recipes
title: Recipes        # optional
entry_id: <config entry id>  # optional if only one account is set up
label: Dinner         # optional
```

The meal plan view starts its week on the first weekday set in your Home Assistant profile, or Monday.

Recipes are read-only: they can't be added, edited or deleted from Home Assistant. Shopping list and meal plan changes made in the card, including those started from a recipe, run as the Home Assistant user viewing it, so that user's permissions apply.

## Troubleshooting

- **The card isn't in the card picker, or a dashboard says "Custom element doesn't exist: recipesage-card":** reload the page. Check that **Settings → Dashboards → ⋮ → Resources** lists `/recipesage/recipesage-card.js`; if your resources are in YAML, add it as described in [The card](#the-card).
- **"No RecipeSage API was found at this address":** check the address opens RecipeSage in a browser. For self-hosted instances behind a reverse proxy, make sure `/api` is passed through. The integration follows redirects, but not from `https://` to `http://`; if your proxy does that, enter the `http://` address yourself.
- **Diagnostics:** **Settings → Devices & services → RecipeSage → ⋮ → Download diagnostics.** The download leaves out the token, email, address and account ID.
- **Debug logs:** these never contain the session token or your password.
