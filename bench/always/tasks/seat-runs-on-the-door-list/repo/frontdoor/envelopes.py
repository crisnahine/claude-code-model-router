"""Labels for the envelopes that wait at the desk: one for each party that picks its tickets up."""
from frontdoor.seats import seat_text


def render(performance):
    day = performance.starts.strftime("%d.%m.")
    return "".join(
        f"{party.name or '(no name)'} | {party.ref} | {day} | {seat_text(party.seats)}\n"
        for party in performance.parties
        if party.pick_up
    )
