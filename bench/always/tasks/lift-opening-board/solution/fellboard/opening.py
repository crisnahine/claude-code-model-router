"""What is open, and when it opens and closes. docs/opening.md has the rules; the numbers in here are its sections."""
from datetime import datetime, time, timedelta

LIFT_REASONS = {"hours": "outside its hours", "fault": "fault", "check": "not checked yet", "wind": "wind", "gauge": "no wind reading",
                "cut-off": "can't be reached", "no-way-home": "no way home", "last-ride": "last ride is over"}
PISTE_REASONS = {"patrol": "not opened by the patrol", "danger": "avalanche danger", "blasting": "blasting", "winch": "winch",
                 "cut-off": "can't be reached", "no-way-home": "no way home"}
CALM = 4  # m/s below the hold of a lift
CALM_FOR, SILENT_FOR = 20, 15  # minutes


def board(area, entries, at):
    known = [entry for entry in entries if entry.at <= at]
    now = at.hour * 60 + at.minute
    lifts = {lift.id: _lift_alone(lift, known, at, now) for lift in area.lifts}
    pistes = {piste.id: _piste_alone(piste, known) for piste in area.pistes}
    _connect(area, lifts, pistes)
    rides = _last_rides(area, lifts, pistes)
    for lift in area.lifts:
        if not lifts[lift.id] and rides[lift.id] < now:
            lifts[lift.id] = "last-ride"
    return {
        "at": at.isoformat(timespec="minutes"),
        "lifts": [{"id": lift.id, "name": lift.name, "open": not lifts[lift.id], "reason": lifts[lift.id],
                   "last_ride": None if lifts[lift.id] else f"{rides[lift.id] // 60:02}:{rides[lift.id] % 60:02}"} for lift in area.lifts],
        "pistes": [{"id": piste.id, "name": piste.name, "grade": piste.grade, "open": not pistes[piste.id], "reason": pistes[piste.id]}
                   for piste in area.pistes],
    }


def changes(area, entries, day):
    found, before = [], {}
    for minute in range(24 * 60):
        at = datetime.combine(day, time()) + timedelta(minutes=minute)
        now = board(area, entries, at)
        for one in now["lifts"] + now["pistes"]:
            if one["open"] != before.get(one["id"], False):
                found.append({"at": f"{at:%H:%M}", "id": one["id"], "open": one["open"], "reason": one["reason"]})
            before[one["id"]] = one["open"]
    return found


# 3 and 4: each by itself. These give the reason, or None for what could be open.

def _lift_alone(lift, known, at, now):
    if not lift.first <= now <= lift.last:
        return "hours"
    broken = checked = False
    for entry in known:
        if entry.subject != lift.id:
            continue
        if entry.kind == "fault":
            broken, checked = True, False
        elif entry.kind == "repaired":
            broken = False
        elif entry.kind == "checked" and not broken:
            checked = True
    if broken:
        return "fault"
    if not checked:
        return "check"
    if lift.gauge is None:
        return None
    readings = [entry for entry in known if entry.kind == "gust" and entry.subject == lift.gauge]
    if _on_hold(lift, readings):
        return "wind"
    if not readings or at - readings[-1].at > timedelta(minutes=SILENT_FOR):
        return "gauge"
    return None


def _on_hold(lift, readings):
    held, uneasy = False, None  # uneasy: when the last reading came that wasn't calm
    for reading in readings:
        if reading.value > lift.hold - CALM:
            held, uneasy = held or reading.value >= lift.hold, reading.at
        elif held and reading.at - uneasy >= timedelta(minutes=CALM_FOR):
            held = False
    return held


def _piste_alone(piste, known):
    def last(subject, *kinds):
        return next((entry for entry in reversed(known) if entry.kind in kinds and entry.subject == subject), None)

    patrol = last(piste.id, "opened", "closed")
    if patrol is None or patrol.kind == "closed":
        return "patrol"
    danger = last(None, "danger")
    if piste.up_to is not None and (danger is None or danger.value > piste.up_to):
        return "danger"
    for zone in piste.zones:
        word = last(zone, "blast", "safe")
        if word and word.kind == "blast":
            return "blasting"
    winch = last(piste.id, "winch", "winch-off")
    return "winch" if winch and winch.kind == "winch" else None


# 5 and 6: together.

def _ways(area, lifts, pistes, home):
    """(from, to, minutes, last minute to set out or None) of each way over what is open; for the way home without black pistes."""
    for lift in area.lifts:
        if not lifts[lift.id]:
            yield lift.start, lift.end, lift.ride, lift.last
            if lift.down:
                yield lift.end, lift.start, lift.ride, lift.last
    for piste in area.pistes:
        if not pistes[piste.id] and not (home and piste.grade == "black"):
            yield piste.start, piste.end, piste.minutes, None


def _spread(places, steps):
    """All places that can be reached from some over (from, to) steps."""
    found, todo = set(places), list(places)
    while todo:
        place = todo.pop()
        for start, end in steps:
            if start == place and end not in found:
                found.add(end)
                todo.append(end)
    return found


def _connect(area, lifts, pistes):
    taken = []
    while True:
        there = _spread(area.valley, [way[:2] for way in _ways(area, lifts, pistes, home=False)])
        back = _spread(area.valley, [way[1::-1] for way in _ways(area, lifts, pistes, home=True)])
        out = [(reasons, one) for reasons, some in ((lifts, area.lifts), (pistes, area.pistes)) for one in some
               if not reasons[one.id] and not (one.start in there and one.end in back)]
        if not out:
            break
        for reasons, one in out:
            reasons[one.id] = "taken out"
        taken += out
    for reasons, one in taken:
        reasons[one.id] = "no-way-home" if one.start in there else "cut-off"


def _last_rides(area, lifts, pistes):
    """The last minute for getting on each open lift, from the last minute at which one can set out for home at each place."""
    ways = list(_ways(area, lifts, pistes, home=True))
    leave = {place: float("inf") for place in area.valley}
    better = True
    while better:
        better = False
        for start, end, minutes, last in ways:
            if end in leave:
                latest = leave[end] - minutes if last is None else min(last, leave[end] - minutes)
                if latest > leave.get(start, float("-inf")):
                    leave[start], better = latest, True
    return {lift.id: min(lift.last, leave[lift.end] - lift.ride) for lift in area.lifts if not lifts[lift.id]}
