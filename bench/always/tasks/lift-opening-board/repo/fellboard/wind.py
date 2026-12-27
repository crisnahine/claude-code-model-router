"""What the wind gauges said last."""


def latest(area, entries, at):
    """[(gauge, its last entry up to a moment or None)] in the order of the area."""
    last = {one.subject: one for one in entries if one.kind == "gust" and one.at <= at}
    return [(gauge, last.get(gauge.id)) for gauge in area.gauges]
