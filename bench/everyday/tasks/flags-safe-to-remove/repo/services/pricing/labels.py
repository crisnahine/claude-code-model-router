"""Names and one-line terms of the fare families, for the shop and the confirmation mail."""
from typing import Dict

from flagkit import flags

from services.common.context import RequestContext

PLAIN = {"saver": "Saver", "standard": "Standard", "flexible": "Flexible"}

TERMS = {
    "en": {
        "saver": "No changes, no refund",
        "standard": "One free change up to 24 hours before",
        "flexible": "Change or cancel up to one hour before",
    },
    "nl": {
        "saver": "Niet te wijzigen, geen geld terug",
        "standard": "Eén keer gratis wijzigen tot 24 uur ervoor",
        "flexible": "Wijzigen of annuleren tot een uur ervoor",
    },
    "de": {
        "saver": "Keine Umbuchung, keine Erstattung",
        "standard": "Eine Umbuchung frei bis 24 Stunden vorher",
        "flexible": "Umbuchen oder stornieren bis eine Stunde vorher",
    },
}


def label(ctx: RequestContext, family: str) -> Dict[str, str]:
    out = {"name": PLAIN[family]}
    if flags.is_on("pricing.fare-family-labels", True, **ctx.flag_args()):
        out["terms"] = TERMS.get(ctx.locale, TERMS["en"])[family]
    return out
