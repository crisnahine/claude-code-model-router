"""What differs between our environments, and the lengths of time that more than one module uses."""
import os

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://localhost/pellworth")
CACHE_URL = os.environ.get("CACHE_URL", "quill://localhost:7301/0")
SESSION_CACHE_URL = os.environ.get("SESSION_CACHE_URL", "quill://localhost:7301/1")

MINUTE = 60
HOUR = 60 * MINUTE
DAY = 24 * HOUR

# How long things are kept in a cache, in seconds.
NEVER_ENDS = 0
SEARCH_TTL = 5 * MINUTE
SESSION_TTL = 14 * DAY
BASKET_TTL = 30 * DAY
SAVED_FOR_LATER_TTL = 60 * DAY
ACCOUNT_BASKET_TTL = 180 * DAY
CONSENT_TTL = 90 * DAY
TRUSTED_DEVICE_TTL = 365 * DAY

# Delivery
SLOT_HOLD_SECONDS = 20
DRIVER_SEEN_TTL = 2 * MINUTE
DEPOT = (52.7731, -1.2098)

# Limits for one visitor
LOGIN_ATTEMPTS = 8
LOGIN_WINDOW = 15 * MINUTE
COUPON_ATTEMPTS = 20
