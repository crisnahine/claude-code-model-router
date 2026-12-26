"""What a late loan costs. docs/fees.md has the rules in words."""

RATES = {"standard": 20, "concession": 10, "group": 50}  # pence for each day
DAYS_OF_GRACE = 3


def days_late(loan, today):
    """Days between the due date and the day it came back, or today for a loan that is still out."""
    return max(0, ((loan.back or today) - loan.due).days)


def fee(loan, member, item, today):
    """Nothing for the days of grace. After them every day counts, those of grace too, up to the item's deposit."""
    late = days_late(loan, today)
    if late <= DAYS_OF_GRACE:
        return 0
    return min(late * RATES[member.kind], item.deposit)
