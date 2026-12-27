"""Settings. What differs between our machines comes from the environment."""
import os

DATABASE = os.environ.get("LARKMOOR_DATABASE", "larkmoor.sqlite3")

PAYWICK_URL = os.environ.get("LARKMOOR_PAYWICK_URL", "https://api.paywick.example")
PAYWICK_KEY = os.environ.get("LARKMOOR_PAYWICK_KEY", "")
PAYWICK_WEBHOOK_SECRET = os.environ.get("LARKMOOR_PAYWICK_WEBHOOK_SECRET", "")
PAYWICK_TIMEOUT_SECONDS = 10
PAYWICK_ATTEMPTS = 3

# Whole minor units, by currency. The shop sells in these two alone.
APPROVAL_LIMIT = {"EUR": 20000, "GBP": 17500}
FREE_SHIPPING_FROM = {"EUR": 7500, "GBP": 6500}

REFUND_WINDOW_DAYS = 30
STUCK_AFTER_HOURS = 24

STAFF_MAILBOX = "orders@larkmoor.example"
BUYERS_MAILBOX = "buying@larkmoor.example"
