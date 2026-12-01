# 0003: One write path, conflict checks and last-write-wins windows

Status: accepted (2026-12-01)

## Context

Requirement 2 in CLAUDE.md is "edit only what changed, detect conflicts or document the last-write-wins window". Writes can come from services, to-do and calendar entities, and the card. The RecipeSage API has no version check on ordinary updates:

- `updateShoppingListItems` is a partial update (only the fields sent change).
- `updateMealPlanItems` replaces every field of an item.
- The `upsert*` procedures do check `updatedAt`, but they overwrite every field and silently skip stale items, so they don't fit edits.
- `createShoppingListItems` and `createMealPlanItems` return no IDs, only the `reference` the call was tagged with.

## Decision

All writes go through `WriteGateway`, which does these steps in order:

1. **Permission check** ([0004](0004-permissions-audit-undo.md)).
2. **Conflict check:**
   - Refetch the affected items.
   - For an edit or delete, compare each item's `updatedAt` with the version the caller acted on: from entity state, the card, or the `updated_at` a service caller passes.
   - If it differs, refuse with an error that includes the current values.
   - Service calls that don't pass a version skip this check, which is documented.
3. **Minimal write:**
   - Shopping list items: send only the changed fields.
   - Meal plan items: fill in the untouched fields from the refetch in step 2.
   - Every call is tagged with a new `reference` UUID.
4. **Find new IDs:** after a create, refetch the list and match items by title and creation time within the call's window. If that's ambiguous, record the create without IDs, and undo will refuse it.
5. **Journal and event** ([0004](0004-permissions-audit-undo.md)).

Never call `upsert*` or the deprecated single-item update.

## Consequences

- **Remaining last-write-wins window:** one round trip between the refetch and the write.
  - For shopping list items, a change to the same field in that window is lost; other fields are safe.
  - For meal plan items, a change to any field in that window is lost, because the API replaces the whole item.
  - Both go in `docs/usage.md`.
- Each write costs an extra read. Writes are user-paced, so the cost doesn't matter. On rate-limited hosted instances, batch services do one refetch per list, not one per item.
