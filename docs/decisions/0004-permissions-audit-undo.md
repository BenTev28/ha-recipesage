# 0004: Permissions, audit log and undo

Status: accepted (2026-12-01)

## Context

The requirements ask for per-user write permissions, an audit log, and undo for any change. RecipeSage's API has no per-HA-user scopes, and the one session token can do anything the account can. So these have to live in the integration.

## Decision

**Permissions**
- Each config entry's options hold an allowlist of HA user IDs, with separate rights:
  - `shopping_list_write`
  - `meal_plan_write`
- By default, HA administrators have both and other users have neither.
- A separate option, `allow_automations`, controls calls whose context has no user (automations and scripts). It defaults to on.
- `WriteGateway` enforces the allowlist on every write. A denied call raises `Unauthorized` and is still journaled, as a denial.
- Reads aren't restricted: HA has no per-entity read control to build on.
- Any HA administrator can change these options, so the allowlist limits non-admin users and automations. It does not limit other admins.

**Audit log**
- A `helpers.storage.Store` per config entry holds the journal.
- Each entry records:
  - an ID and a time;
  - the HA user ID and the account;
  - the action and its target (list or plan, item IDs);
  - the before and after values of the fields touched;
  - the `reference`;
  - the result (done, refused, denied, undone).
- It never holds tokens, passwords or URLs.
- Size and age caps are set in options, with defaults of 1,000 entries and 90 days.
- Each entry also goes to the HA logbook, and can be read through the `recipesage.get_audit_log` service and the card.
- Changes made outside HA aren't journaled, but they do fire `origin: external` events that the recorder keeps.

**Undo**
- `recipesage.undo` takes a journal entry ID (or `last`, meaning the caller's most recent change) and applies the inverse:
  - create → delete;
  - delete → recreate (it gets a new ID; the journal entry is updated);
  - edit → restore the old values of the fields that were touched.
- It goes through the gateway, so it needs the same permission, and it refuses if the target's `updatedAt` no longer matches the journaled after-state.
- Undo covers only changes made through HA.

## Consequences

- RecipeSage's own apps never see the permissions. Anyone with the RecipeSage login can still do anything there.
- Undoing a delete can't restore the item's original ID or creator. The recreated item's creator is the account HA acts as, and `docs/usage.md` says so.

## Implementation notes (phase 3, 2026-12-01)

- **Options:** options are split into three screens: recipe pick lists, who can make changes, and change history. Until the "who can make changes" form is saved, HA administrators can write and other users can't. Once it's saved, only the users ticked can, administrators included.
- **Undo, "last":** `last` means the caller's own most recent change that is still undoable. For automations, which have no user, it's the last change made by an automation.
- **Undo, conflicts:** an undo is refused if any item it would touch has a different `updatedAt` from the one recorded after the original change.
- **Undo, limits:**
  - An undo can't itself be undone.
  - A change that was refused, failed, or already undone can't be undone.
  - An add whose new items couldn't be identified can't be undone.
- **Categories:** RecipeSage's API can't clear a shopping item's category, only replace it. So undoing a change that set a category on an item that had none leaves the new category in place.
- **Undo from the card:** card commands run as the viewing HA user, so the same permissions apply.
