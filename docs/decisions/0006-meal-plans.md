# 0006: Meal plans in Home Assistant

Status: accepted (2026-12-02)

## Context

The requirements ask for meal plans on dashboards, for adding and removing recipes, and for "editing recipe order and timing", by hand or from automations. They also ask for change triggers, and for showing (and choosing) who added or edited an item.

What RecipeSage's API offers:

- **Reads by date range only.** `getMealPlanItemsByDateRange` returns a plan's items between two dates. There's no "everything" read that scales.
- **Items:** each has a title, a date (no time), a meal, an optional recipe and notes. The meal is free text. Each plan offers default meals (breakfast, lunch, dinner, snacks, other) or its own list (`customMealOptions`).
- **No order:** RecipeSage sorts a day's items by meal. Items within one meal have no order.
- **Full replace:** an item update replaces every field ([0003](0003-write-gateway.md)).

Home Assistant's calendar entity is the natural place for meal plans. But its calendar panel creates, edits and deletes events through websocket commands that call the entity without passing the acting user. Calls through the `calendar.*` actions do carry the user; the panel's don't.

## Decision

- **Calendar, read-only.** Each meal plan is a `calendar` entity of all-day events titled "Meal: item". The description holds the notes, the linked recipe, who added the item in RecipeSage, and who last changed it in HA.
  - The calendar takes no changes. If it did, a change from the calendar panel would reach the integration with no user. Permissions couldn't be checked, and the change history couldn't say who made it. That would break the rule that every write goes through the write gateway as a known caller ([0004](0004-permissions-audit-undo.md)).
  - Changes go through the integration's services and the card, which always know the caller.
- **Services** target the calendar entity:
  - `add_meal_plan_item`: a recipe (by title or ID), any title, or both;
  - `update_meal_plan_item`: move to another day or meal, retitle, change notes;
  - `delete_meal_plan_items`;
  - `reorder_meal_plan_items`.
- **Meals** are checked against the plan's own meals, in any letter case, and stored in the plan's spelling.
- **Items named by title:** titles repeat across days, for example "Leftovers". A title picks the nearest upcoming item (today or later), then the most recent past one, unless a date narrows it.
- **Recipes named by title** come from the account's own recipe book. A title shared by two recipes is refused; use the ID instead. An ID that isn't in the book is looked up in RecipeSage (read-only), so a friend's shared recipe works too.
- **Mirrored window:** the integration keeps each plan's items from 180 days back to 400 days ahead, the window the write gateway already used. Items leaving the window at midnight aren't reported as removed. Calendar reads outside the window go to RecipeSage directly. The card's week view doesn't page outside it.
- **Order within a meal** is kept in HA only, per account (`.storage/recipesage.meal_plan_order.<entry id>`).
  - Reordering needs the same "can change meal plans" permission as other changes.
  - It sends nothing to RecipeSage, isn't in the change history, and can't be undone.
  - Items never reordered sort by title.
- **Shared plumbing:** shopping lists and meal plans share one coordinator base (`lists.py`). It covers polling (every 2 minutes while the realtime connection is down, every 30 while it's up), realtime refreshes, `origin: external` change events, and the HA-only order.
- **Who made a change:** the write gateway now records the change history entry before handing the new items to the coordinators. So the first update the card and entities get already names the HA user who made the change. This applies to shopping lists as well.

## Consequences

- The built-in calendar card and panel show meal plans, but changes there are refused with "not supported". Users change plans with the card or the services.
- An automation can say "move Leftovers to Friday" without knowing item IDs. When titles repeat, it may need a date.
- RecipeSage's own apps don't show the HA-only order.
