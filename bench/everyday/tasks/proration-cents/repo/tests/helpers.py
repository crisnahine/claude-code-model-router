"""Short ways to write an account in a test. Run the tests from the repository's root."""
from pathlib import Path

from tollbook.catalog import Catalog

ROOT = Path(__file__).resolve().parent.parent
CATALOG = Catalog.load(ROOT / "data")
ACCOUNTS = ROOT / "data" / "accounts"


def entry(at, kind, **data):
    return {"at": at, "type": kind, **data}


def account(*journal, zone="Europe/Berlin", currency="EUR", region="eu-central", interval="month"):
    return {"account": "test-account", "name": "Test Account", "timezone": zone, "currency": currency,
            "tax_region": region, "interval": interval, "journal": list(journal)}


def brief(invoice):
    """An invoice's lines as (kind, item, quantity, days, amount)."""
    return [(x["kind"], x["item"], x["quantity"], x["days"], x["amount"]) for x in invoice["lines"]]
