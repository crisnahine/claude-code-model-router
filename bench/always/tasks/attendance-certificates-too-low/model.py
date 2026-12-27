"""What the pages of a school have to say by docs/, worked out from plain rows and without the work's code. check.py and
generate.py use it. A school is a dict: name, town, buildings, closures, courses, changes, participants, register."""
import csv
import io
import json
from datetime import date, timedelta

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def when(text):
    return date(*map(int, text.split("-")))


def short(d):
    return f"{DAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1][:3]}"


def run_of(a, b):
    return short(a) if a == b else f"{short(a)} to {short(b)}"


def full(d):
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def hhmm(minutes):
    return "%02d:%02d" % divmod(minutes, 60)


def of_clock(text):
    return int(text[:2]) * 60 + int(text[3:])


class Model:
    def __init__(self, school):
        self.s = school
        self.closed = {}
        for building in school["buildings"]:
            days = {}
            for c in sorted(school["closures"], key=lambda c: c["announced"], reverse=True):
                if c["building"] in (building, "all"):
                    d = when(c["first"])
                    while d <= when(c["last"]):
                        days[d] = c  # the one announced first is written last
                        d += timedelta(1)
            self.closed[building] = days
        self.plans = {c["id"]: self.plan(c) for c in school["courses"]}

    def plan(self, c):
        closed, d, out = self.closed[c["building"]], when(c["first_day"]), []
        slots = sorted((DAYS.index(s["weekday"]), of_clock(s["start"]), s["minutes"]) for s in c["slots"])
        while len(out) < c["lessons"]:
            known = d in closed and closed[d]["announced"] <= c["planned_on"]
            for weekday, start, minutes in slots:
                if weekday == d.weekday() and not known and len(out) < c["lessons"]:
                    out.append(dict(course=c["id"], n=len(out) + 1, day=d, start=start, minutes=minutes, teacher=c["teacher"], off=False))
            d += timedelta(1)
        for ch in self.s["changes"]:
            if ch["course"] == c["id"]:
                lesson = out[int(ch["lesson"]) - 1]
                if ch["change"] == "moved":
                    lesson["day"] = when(ch["day"])
                    if ch["start"]:
                        lesson["start"] = of_clock(ch["start"])
                elif ch["change"] == "teacher":
                    lesson["teacher"] = ch["teacher"]
                else:
                    lesson["off"] = True
        for lesson in out:
            lesson["closure"] = None if lesson["off"] else closed.get(lesson["day"])
            lesson["held"] = not lesson["off"] and lesson["closure"] is None
        return out

    def course(self, course_id):
        return next(c for c in self.s["courses"] if c["id"] == course_id)

    def share(self, p):
        """Minutes that count, minutes attended, lessons missed."""
        entries = {int(r["lesson"]): r["entry"] for r in self.s["register"].get(p["course"], []) if r["participant"] == p["id"]}
        count = there = missed = 0
        for lesson in self.plans[p["course"]]:
            entry = entries.get(lesson["n"], "late 0")
            if not lesson["held"] or lesson["n"] < int(p["from_lesson"] or 1) or entry == "excused":
                continue
            lost = lesson["minutes"] if entry == "absent" else int(entry.split()[1])
            if 2 * lost > lesson["minutes"]:
                lost = lesson["minutes"]
            count, there, missed = count + lesson["minutes"], there + lesson["minutes"] - lost, missed + (lost == lesson["minutes"])
        return count, there, missed

    def page(self, command, *a):
        return "\n".join(getattr(self, command)(*a)) + "\n"

    def attendance(self, course_id):
        out = [f"{course_id}  {self.course(course_id)['title']}"]
        for p in self.s["participants"]:
            if p["course"] == course_id:
                count, there, missed = self.share(p)
                out.append("%s  %-24s %3d%%  missed %d" % (p["id"], p["name"], 100 * there // count if count else 0, missed))
        return out

    def certificate(self, participant_id):
        p = next(p for p in self.s["participants"] if p["id"] == participant_id)
        count, there, _ = self.share(p)
        percent = 100 * there // count if count else 0
        if percent < 80:
            return [f"No certificate: {p['name']} attended {percent}% of {p['course']}, and 80% are needed."]
        held = [x["day"] for x in self.plans[p["course"]] if x["held"]]
        return ["CERTIFICATE OF ATTENDANCE", "", p["name"], f"took part in the course {self.course(p['course'])['title']} ({p['course']})",
                f"from {full(min(held))} to {full(max(held))}.", "",
                f"Attended: {there // 45} of {count // 45} units of 45 minutes ({percent}%).", "", f"{self.s['name']}, {self.s['town']}"]

    def lessons(self, course_id):
        c = self.course(course_id)
        out = [f"{course_id}  {c['title']}  {self.s['buildings'][c['building']]}, room {c['room']}"]
        for x in self.plans[course_id]:
            note = "" if x["held"] else "  cancelled" + (": " + x["closure"]["reason"] if x["closure"] else "")
            out.append("%3d  %-10s  %s-%s  %s%s" % (x["n"], short(x["day"]), hhmm(x["start"]), hhmm(x["start"] + x["minutes"]), x["teacher"], note))
        return out

    def calendar(self, course_id):
        c = self.course(course_id)
        out = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//{self.s['name']}//termbook//EN"]
        for x in self.plans[course_id]:
            at = [f"{x['day']:%Y%m%d}T{hhmm(m).replace(':', '')}00" for m in (x["start"], x["start"] + x["minutes"])]
            out += ["BEGIN:VEVENT", f"UID:{course_id}-{x['n']}@termbook.tarnholt.example", f"DTSTART:{at[0]}", f"DTEND:{at[1]}",
                    f"SUMMARY:{c['title']}, lesson {x['n']}", f"LOCATION:{self.s['buildings'][c['building']]}, room {c['room']}",
                    f"STATUS:{'CONFIRMED' if x['held'] else 'CANCELLED'}", "END:VEVENT"]
        return out + ["END:VCALENDAR"]

    def pay(self, teacher, month):
        own = []
        for plan in self.plans.values():
            for x in plan:
                near = x["closure"] is not None and x["day"] - when(x["closure"]["announced"]) < timedelta(7)
                if x["teacher"] == teacher and x["day"].isoformat()[:7] == month and (x["held"] or near):
                    own.append((x["day"], x["start"], x["course"], x))
        own.sort(key=lambda one: one[:3])
        out = ["%-10s  %s  %s  %d min%s" % (short(d), hhmm(start), course, x["minutes"], "" if x["held"] else "  short notice")
               for d, start, course, x in own]
        return out + ["%.2f hours" % (sum(one[3]["minutes"] for one in own) / 60)]

    def runs(self, building):
        """Runs of closed days: [first, last, reasons]."""
        out = []
        for d in sorted(self.closed[building]):
            if out and out[-1][1] == d - timedelta(1):
                out[-1][1] = d
            else:
                out.append([d, d, []])
        for run in out:
            own = [c for c in self.s["closures"] if c["building"] in (building, "all") and run[0] <= when(c["first"]) <= run[1]]
            for c in sorted(own, key=lambda c: c["first"]):
                if c["reason"] not in run[2]:
                    run[2].append(c["reason"])
        return out

    def notice(self, building, since):
        runs = [r for r in self.runs(building) if r[1] >= when(since)]
        return [f"{self.s['buildings'][building]} is closed"] + [f"  {run_of(a, b)}: {' / '.join(why)}" for a, b, why in runs] + \
               ["  on no day that we know of"] * (not runs)

    def openings(self, building, first, last):
        out, d = [], when(first)
        while d <= when(last):
            if d not in self.closed[building]:
                if out and out[-1][1] == d - timedelta(1):
                    out[-1][1] = d
                else:
                    out.append([d, d])
            d += timedelta(1)
        return [f"{run_of(a, b)}  {(b - a).days + 1}" for a, b in out]

    def rooms(self, day):
        d, out = when(day), []
        for building, name in self.s["buildings"].items():
            if d in self.closed[building]:
                out.append(f"{name}: closed, {self.closed[building][d]['reason']}")
                continue
            here = sorted((x["start"], self.course(x["course"])["room"], x["course"], x["n"], x["teacher"])
                          for plan in self.plans.values() for x in plan
                          if x["held"] and x["day"] == d and self.course(x["course"])["building"] == building)
            out += [f"{name}:"] + [f"  {hhmm(start)}  room {room}  {course}, lesson {n}, {teacher}" for start, room, course, n, teacher in here]
        return out


def _csv(columns, rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def save(school, folder):
    """The files of docs/data.md for a school."""
    about = {key: school[key] for key in ("name", "town", "buildings", "courses")}
    files = {"school.json": json.dumps(about, indent=2, ensure_ascii=False) + "\n",
             "closures.csv": _csv(["first", "last", "building", "announced", "reason"], school["closures"]),
             "changes.csv": _csv(["course", "lesson", "change", "day", "start", "teacher"], school["changes"]),
             "participants.csv": _csv(["id", "name", "course", "from_lesson"], school["participants"])}
    for course_id, rows in school["register"].items():
        files[f"register/{course_id}.csv"] = _csv(["lesson", "participant", "entry"], rows)
    for name, text in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
