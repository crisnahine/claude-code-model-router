"""The people on a booking, and what we ask about them."""
import datetime as dt
import re
from dataclasses import dataclass
from typing import List, Optional

from flagkit import flags

from services.common.context import RequestContext

PASSPORT_NUMBER = re.compile(r"[A-Z0-9]{6,9}")
MRZ_LINE = re.compile(r"[A-Z0-9<]{44}")
INTERNATIONAL_PORTS = {"HVN", "OSK", "ZEB"}


@dataclass
class Passenger:
    first_name: str
    last_name: str
    born: dt.date
    passport: str = ""
    nationality: str = ""

    def age_on(self, day: dt.date) -> int:
        return day.year - self.born.year - ((day.month, day.day) < (self.born.month, self.born.day))


def needs_passport(origin: str, destination: str) -> bool:
    return origin in INTERNATIONAL_PORTS or destination in INTERNATIONAL_PORTS


def fields_to_ask(ctx: RequestContext, origin: str, destination: str) -> List[str]:
    """The fields of the passenger form, in order."""
    fields = ["first_name", "last_name", "born"]
    if needs_passport(origin, destination):
        if flags.is_on("booking.passport-scan", fallback=True, **ctx.flag_args()):
            fields.append("passport_photo")
        fields += ["passport", "nationality"]
    return fields


def read_mrz(lines: List[str]) -> Optional[dict]:
    """Name, number and nationality from the two lines at the foot of a passport page, or None when the scan is bad."""
    if len(lines) != 2 or not all(MRZ_LINE.fullmatch(line) for line in lines):
        return None
    names = lines[0][5:].split("<<", 1)
    number = lines[1][:9].rstrip("<")
    if len(names) != 2 or not PASSPORT_NUMBER.fullmatch(number):
        return None
    return {
        "last_name": names[0].replace("<", " ").strip().title(),
        "first_name": names[1].replace("<", " ").strip().title(),
        "passport": number,
        "nationality": lines[1][10:13].rstrip("<"),
    }


def may_book_without_account(ctx: RequestContext, total_pence: int, party: int) -> bool:
    """Guests may pay for a small booking. Large parties need an account, since their names change up to the day."""
    if not flags.is_on("booking.guest-checkout", fallback=True, **ctx.flag_args()):
        return False
    return party <= 9 and total_pence <= 150_000
