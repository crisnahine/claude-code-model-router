"""Every cache we have. Each has a prefix of its own, so that a purge of one leaves the others alone."""
import quillcache

from pellworth.infra import settings

# Products, category pages and search results, as the shop gets them.
CATALOG = quillcache.connect(settings.CACHE_URL, prefix="cat:", socket_timeout=1.0)

# Quotes are objects with Decimals in them, and never leave the back end.
PRICES = quillcache.connect(
    settings.CACHE_URL,
    prefix="price:",
    serializer="pickle",
    default_ttl=15 * settings.MINUTE,
    socket_timeout=1.0,
)

# The app reads baskets too, so they have to be JSON.
BASKETS = quillcache.connect(settings.CACHE_URL, prefix="basket:", serializer="json", socket_timeout=1.0)

COUNTERS = quillcache.connect(settings.CACHE_URL, prefix="n:", serializer="json", socket_timeout=0.5)

# Where an order is, for the page that a customer looks at ten times on the day.
TRACKING = quillcache.connect(settings.CACHE_URL, prefix="track:", socket_timeout=1.0)

SLOTS = quillcache.connect(settings.CACHE_URL, prefix="slot:", socket_timeout=1.0)

SESSIONS = quillcache.connect(settings.SESSION_CACHE_URL, prefix="sess:", default_ttl=0, socket_timeout=0.5)

REPORTS = quillcache.connect(settings.CACHE_URL, prefix="rep:", serializer="pickle", socket_timeout=5.0)

BY_NAME = {
    "catalog": CATALOG,
    "prices": PRICES,
    "baskets": BASKETS,
    "counters": COUNTERS,
    "tracking": TRACKING,
    "slots": SLOTS,
    "sessions": SESSIONS,
    "reports": REPORTS,
}
