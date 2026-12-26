"""The calendar of the crane: one event for each day on which a boat has to go back into the water."""
import datetime

from slipway.walk import walk


def _text(value):
    """Text as RFC 5545 wants it."""
    for sign in "\\;,":
        value = value.replace(sign, "\\" + sign)
    return value.replace("\n", "\\n")


def _folded(line):
    """No line has more than 75 bytes. What is left goes on in the next one, after a space."""
    out, rest = [], line
    while len(rest.encode("utf-8")) > 75:
        cut = 74
        while len(rest[:cut].encode("utf-8")) > 74:
            cut -= 1
        out.append(rest[:cut])
        rest = " " + rest[cut:]
    return "\r\n".join([*out, rest])


def calendar(get, now):
    """Jobs without a day aren't in it, and neither are those that are done."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Hollin Reach Boatyard//Slipway//EN"]
    for job in walk(get, "jobs", 20, sort="due"):
        if job["due"] is None or job["status"] == "done":
            continue
        day = datetime.date.fromisoformat(job["due"])
        lines += [
            "BEGIN:VEVENT",
            f"UID:job-{job['number']}@slipway.hollin-reach.example",
            f"DTSTAMP:{now:%Y%m%dT%H%M%S}",
            f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
            f"SUMMARY:{_text(job['boat'])}",
            f"DESCRIPTION:{_text('J-{} for {}: {}'.format(job['number'], job['customer'], job['work']))}",
            "END:VEVENT",
        ]
    return "\r\n".join([_folded(line) for line in lines] + ["END:VCALENDAR", ""])
