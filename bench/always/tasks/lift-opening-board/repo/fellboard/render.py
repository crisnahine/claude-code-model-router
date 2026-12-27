"""Text for people."""

SENTENCES = {
    "checked": "{name} checked",
    "fault": "{name} has a fault",
    "repaired": "{name} repaired",
    "gust": "gust of {value} m/s at {name}",
}


def log_text(area, entries, kinds):
    lines = []
    for one in entries:
        name = area.named(kinds[one.kind].about)[one.subject]
        note = f" ({one.note})" if one.note else ""
        lines.append(f"{one.at:%H:%M} " + SENTENCES[one.kind].format(name=name, value=one.value) + note)
    return "\n".join(lines) or "Nothing in the log"


def wind_text(readings, at):
    lines = []
    for gauge, reading in readings:
        said = f"{reading.value} m/s, {(at - reading.at).seconds // 60} min ago" if reading else "no reading today"
        lines.append(f"{gauge.name}: {said}")
    return "\n".join(lines)
