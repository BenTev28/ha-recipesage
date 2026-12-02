"""Constants for recipesage."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "recipesage"
VERSION: Final = "0.4.0b1"  # must equal manifest.json "version" (tests/test_version.py)

CONF_USER_ID: Final = "user_id"

# Options: which labels and friends get their own pick list (select entity).
CONF_LABEL_LISTS: Final = "label_lists"
CONF_FRIEND_LISTS: Final = "friend_lists"

# How often to check the session is still valid. Each check also extends the
# token's 60-day lifetime (docs/decisions/0001).
SESSION_CHECK_INTERVAL: Final = timedelta(minutes=30)

# How often to refresh recipes, labels and friends. Recipes change rarely.
RECIPE_REFRESH_INTERVAL: Final = timedelta(hours=1)
# A friend's recipes fetched for the card are reused for this long.
FRIEND_RECIPES_TTL: Final = timedelta(minutes=10)

# Pick lists longer than this are cut short (very long selects are unusable
# and bloat HA's state machine). Documented in docs/usage.md.
MAX_PICK_LIST_OPTIONS: Final = 1000

# The Lovelace card, served by the integration (docs/decisions/0005).
CARD_FILENAME: Final = "recipesage-card.js"
CARD_URL: Final = f"/{DOMAIN}/{CARD_FILENAME}"

# Permissions (docs/decisions/0004). A writers list of None means "HA administrators".
CONF_SHOPPING_LIST_WRITERS: Final = "shopping_list_writers"
CONF_MEAL_PLAN_WRITERS: Final = "meal_plan_writers"
CONF_ALLOW_AUTOMATIONS: Final = "allow_automations"

# Audit journal retention.
CONF_AUDIT_MAX_ENTRIES: Final = "audit_max_entries"
CONF_AUDIT_RETENTION_DAYS: Final = "audit_retention_days"
DEFAULT_AUDIT_MAX_ENTRIES: Final = 1000
DEFAULT_AUDIT_RETENTION_DAYS: Final = 90

KIND_SHOPPING_LIST: Final = "shopping_list"
KIND_MEAL_PLAN: Final = "meal_plan"

# Fired for every change to a shopping list or meal plan, from HA or elsewhere.
EVENT_SHOPPING_LIST_CHANGED: Final = "recipesage_shopping_list_changed"
EVENT_MEAL_PLAN_CHANGED: Final = "recipesage_meal_plan_changed"

# Dispatcher signals from the realtime listener, formatted with the entry ID.
SIGNAL_SHOPPING_LIST_UPDATED: Final = "recipesage_shopping_list_updated_{}"
SIGNAL_MEAL_PLAN_UPDATED: Final = "recipesage_meal_plan_updated_{}"
SIGNAL_REALTIME_STATE: Final = "recipesage_realtime_state_{}"

# Shopping lists: poll rarely while the realtime connection is up, often while it's down.
SHOPPING_POLL_CONNECTED: Final = timedelta(minutes=30)
SHOPPING_POLL_DISCONNECTED: Final = timedelta(minutes=2)
