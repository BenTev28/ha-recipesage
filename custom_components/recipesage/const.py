"""Constants for recipesage."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "recipesage"
VERSION: Final = "0.2.0b1"  # must equal manifest.json "version" (tests/test_version.py)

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
