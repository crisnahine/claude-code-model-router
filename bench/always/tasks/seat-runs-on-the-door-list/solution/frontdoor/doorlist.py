"""The door list: every party with its seats and a box to tick (docs/door-list.md)."""
import textwrap

from frontdoor.seats import run_text

PAGE_LINES = 48
NAME_WIDTH = 24
SEATS_WIDTH = 32


def _head(performance, page):
    when = performance.starts.strftime("%d.%m.%Y %H:%M")
    columns = f"{'Name':<{NAME_WIDTH}}  {'Ref':<6}  {'Seats':<{SEATS_WIDTH}}  {'No.':>3}"
    return [f"STOWBECK HALL   {performance.title}   {when}   page {page}", "", columns, "-" * (len(columns) + 5)]


def _party_lines(party):
    first, *others = textwrap.wrap(run_text(party.seats), SEATS_WIDTH)
    name = (party.name or "(no name)")[:NAME_WIDTH]
    lines = [f"{name:<{NAME_WIDTH}}  {party.ref:<6}  {first:<{SEATS_WIDTH}}  {len(party.seats):>3}  [ ]"]
    lines += [" " * (NAME_WIDTH + 10) + more for more in others]
    return lines


def render(performance):
    pages = [_head(performance, 1)]
    for party in performance.parties:
        lines = _party_lines(party)
        if len(pages[-1]) + len(lines) > PAGE_LINES:
            pages.append(_head(performance, len(pages) + 1))
        pages[-1] += lines
    people = sum(len(party.seats) for party in performance.parties)
    total = ["", f"{len(performance.parties)} parties, {people} people"]
    if len(pages[-1]) + len(total) > PAGE_LINES:
        pages.append(_head(performance, len(pages) + 1))
    pages[-1] += total
    return "\f".join("\n".join(page) + "\n" for page in pages)
