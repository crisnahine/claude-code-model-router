"""The file for the ticket scanners (docs/scanners.md)."""
from frontdoor.seats import seat_text


def render(performance):
    parties = sorted(performance.parties, key=lambda party: party.ref)
    return "".join(f"{party.ref}\t{seat_text(party.seats)}\r\n" for party in parties)
