"""The journal and the notices. docs/journal.md has their fields."""


def note(state, now, what, **more):
    state["journal"].append({"at": now, "what": what, **more})


def tell(state, now, code, subject, lines):
    """A notice for a customer, unless they don't want any."""
    if state["customers"][code]["notices"]:
        state["notices"].append({"at": now, "customer": code, "subject": subject, "lines": lines})
