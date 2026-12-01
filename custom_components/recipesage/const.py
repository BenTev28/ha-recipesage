"""Constants for recipesage."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "recipesage"
VERSION: Final = "0.1.0b1"  # must equal manifest.json "version" (tests/test_version.py)

CONF_USER_ID: Final = "user_id"

# How often to check the session is still valid. Each check also extends the
# token's 60-day lifetime (docs/decisions/0001).
SESSION_CHECK_INTERVAL: Final = timedelta(minutes=30)

# The Lovelace card, served by the integration (docs/decisions/0005).
CARD_FILENAME: Final = "recipesage-card.js"
CARD_URL: Final = f"/{DOMAIN}/{CARD_FILENAME}"
