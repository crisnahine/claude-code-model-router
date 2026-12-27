"""Text for people."""
from fellboard.opening import LIFT_REASONS, PISTE_REASONS

SENTENCES = {
    "checked": "{name} checked",
    "fault": "{name} has a fault",
    "repaired": "{name} repaired",
    "gust": "gust of {value} m/s at {name}",
    "opened": "{name} opened by the patrol",
    "closed": "{name} closed by the patrol",
    "danger": "avalanche danger {value}",
    "blast": "blasting in {name}",
    "safe": "{name} is safe",
    "winch": "winch on {name}",
    "winch-off": "winch off {name}",
}


def log_text(area, entries, kinds):
    lines = []
    for one in entries:
        about = kinds[one.kind].about
        name = area.named(about)[one.subject] if about else None
        note = f" ({one.note})" if one.note else ""
        lines.append(f"{one.at:%H:%M} " + SENTENCES[one.kind].format(name=name, value=one.value) + note)
    return "\n".join(lines) or "Nothing in the log"


def wind_text(readings, at):
    lines = []
    for gauge, reading in readings:
        said = f"{reading.value} m/s, {(at - reading.at).seconds // 60} min ago" if reading else "no reading today"
        lines.append(f"{gauge.name}: {said}")
    return "\n".join(lines)


def board_text(area, board):
    lines = [f"{area.name}, {board['at'].replace('T', ' ')}", "Lifts"]
    for one in board["lifts"]:
        lines.append(f"  {one['name']}: " + (f"open, last ride {one['last_ride']}" if one["open"] else f"closed, {LIFT_REASONS[one['reason']]}"))
    lines.append("Pistes")
    for one in board["pistes"]:
        lines.append(f"  {one['name']} ({one['grade']}): " + ("open" if one["open"] else f"closed, {PISTE_REASONS[one['reason']]}"))
    return "\n".join(lines)


def changes_text(area, changes):
    names, words = {**area.named("lift"), **area.named("piste")}, {**LIFT_REASONS, **PISTE_REASONS}
    return "\n".join(f"{one['at']} {names[one['id']]} " + ("opens" if one["open"] else f"closes, {words[one['reason']]}")
                     for one in changes) or "No changes"
