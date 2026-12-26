"""Figures for the reports."""
import datetime as dt
from decimal import Decimal

from hire.domain.money import text


def month_days(month):
    first = dt.date.fromisoformat(month + "-01")
    following = (first.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    return first, following - dt.timedelta(days=1)


def days_out(bookings, item_id, first, last):
    """On how many days of a period an item was hired out."""
    out = set()
    for booking in bookings:
        if booking["item_id"] != item_id or booking["status"] == "cancelled":
            continue
        day = max(first, dt.date.fromisoformat(booking["start"]))
        while day <= min(last, dt.date.fromisoformat(booking["end"])):
            out.add(day)
            day += dt.timedelta(days=1)
    return len(out)


def utilisation(equipment, bookings, month):
    """The share of days on which the items of each depot were out."""
    first, last = month_days(month)
    length = (last - first).days + 1
    depots = {}
    for item in equipment:
        depots.setdefault(item["depot_id"], []).append(days_out(bookings, item["id"], first, last))
    return [{"depot_id": depot, "items": len(days), "days_out": sum(days),
             "share": round(sum(days) / (length * len(days)), 4)} for depot, days in sorted(depots.items())]


def revenue(invoices, month):
    counted = [i for i in invoices if i["issued"].startswith(month) and i["status"] != "void"]
    return {"month": month, "invoices": len(counted), "net": text(sum((Decimal(i["net"]) for i in counted), Decimal(0))),
            "vat": text(sum((Decimal(i["vat"]) for i in counted), Decimal(0)))}
