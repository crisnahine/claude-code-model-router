"""The loan desk with its van, worked out from docs/ in plain Python, without a database. check.py compares the work with
it. Every method that stands for a command returns the lines that it prints, or None if it is refused."""
import datetime

WEEKDAYS = "Mon Tue Wed Thu Fri Sat Sun".split()
BRANCHES = {"HOL": ("Hollin Bank", (1, 2, 4, 5)), "SKE": ("Skelbeck", (0, 3, 4)), "TAR": ("Tarnbeck", (0, 1, 2, 3, 4, 5))}
TERMS = {"book": (21, 2), "new": (14, 0), "film": (7, 1), "music": (28, 2)}


def plus(day, days):
    return (datetime.date.fromisoformat(day) + datetime.timedelta(days=days)).isoformat()


def weekday(day):
    return datetime.date.fromisoformat(day).weekday()


class Desk:
    def __init__(self):
        self.copies, self.readers, self.loans, self.holds, self.closed, self.stops = {}, {}, [], [], set(), {}
        self.known = {}  # the visits of each stop, until something changes

    # The calendar

    def planned(self, code):
        """{day for which a visit is planned: its day in the round}, for some years ahead."""
        stop, found = self.stops[code], {}
        for n in range(0, 60 * 7 * 4, 7 * stop["weeks"]):
            day = plus(stop["first"], n)
            now = stop["changes"].get(day, day)
            if now:
                found[now] = day
        return found

    def visits(self, code):
        if code not in self.known:
            self.known[code] = sorted(day for day in self.planned(code) if (day, None) not in self.closed)
        return self.known[code]

    def is_open(self, place, day):
        if place in self.stops:
            return day in self.visits(place)
        return weekday(day) in BRANCHES[place][1] and not {(day, None), (day, place)} & self.closed

    def after(self, place, day, count):
        """The count-th day after this one on which the place is open."""
        if place in self.stops:
            return [d for d in self.visits(place) if d > day][count - 1]
        while count:
            day = plus(day, 1)
            count -= self.is_open(place, day)
        return day

    def place(self, code):
        return code in self.stops or code in BRANCHES

    # The desk

    def add_copy(self, barcode, kind, branch, title):
        if barcode in self.copies or kind not in TERMS or branch not in BRANCHES:
            return None
        self.copies[barcode] = (kind, branch, title)
        return [f"{barcode} added"]

    def add_reader(self, number, name):
        if number in self.readers:
            return None
        self.readers[number] = name
        return [f"{number} added"]

    def loan(self, barcode):
        return next((loan for loan in self.loans if loan["barcode"] == barcode and not loan["back"]), None)

    def queue(self, barcode, status):
        return [hold for hold in self.holds if hold["barcode"] == barcode and hold["status"] == status]

    def end_of(self, barcode, at, day):
        return self.after(at, plus(day, TERMS[self.copies[barcode][0]][0] - 1), 1)

    def lend(self, barcode, reader, at, day):
        if barcode not in self.copies or reader not in self.readers or not self.place(at) or not self.is_open(at, day) or self.loan(barcode):
            return None
        for hold in self.queue(barcode, "ready"):
            if hold["reader"] != reader:
                return None
            hold["status"] = "collected"
        due = self.end_of(barcode, at, day)
        self.loans.append({"barcode": barcode, "reader": reader, "at": at, "on": day, "due": due, "renewals": 0, "back": None})
        return [f"due {due}"]

    def renew(self, barcode, day):
        loan = self.loan(barcode)
        if not loan or loan["renewals"] >= TERMS[self.copies[barcode][0]][1] or self.queue(barcode, "waiting"):
            return None
        loan["due"] = max(loan["due"], self.end_of(barcode, loan["at"], day))
        loan["renewals"] += 1
        return [f"due {loan['due']}"]

    def hand_on(self, barcode, day):
        waiting = self.queue(barcode, "waiting")
        if not waiting:
            return None
        waiting[0].update(status="ready", since=day)
        self.keep(waiting[0])
        return waiting[0]

    def keep(self, hold):
        hold["until"] = self.after(hold["pickup"], hold["since"], 2 if hold["pickup"] in self.stops else 7)

    def return_(self, barcode, at, day):
        loan = self.loan(barcode)
        if not loan or not self.place(at) or at in self.stops and not self.is_open(at, day):
            return None
        loan["back"] = day
        hold = self.hand_on(barcode, day)
        return [f"for {hold['reader']} at {hold['pickup']} until {hold['until']}" if hold else "back on the shelf"]

    def hold(self, barcode, reader, pickup, day):
        loan = self.loan(barcode)
        if (barcode not in self.copies or reader not in self.readers or not self.place(pickup) or loan and loan["reader"] == reader
                or any(h["reader"] == reader for s in ("waiting", "ready") for h in self.queue(barcode, s))):
            return None
        hold = {"id": len(self.holds) + 1, "barcode": barcode, "reader": reader, "pickup": pickup, "status": "waiting"}
        self.holds.append(hold)
        if not loan and not self.queue(barcode, "ready"):
            self.hand_on(barcode, day)
        return [f"hold {hold['id']}" + (f" ready until {hold['until']}" if hold["status"] == "ready" else "")]

    def cancel_hold(self, number, day):
        hold = next((h for h in self.holds if h["id"] == number and h["status"] in ("waiting", "ready")), None)
        if not hold:
            return None
        was, hold["status"] = hold["status"], "cancelled"
        if was == "ready":
            self.hand_on(hold["barcode"], day)
        return [f"hold {number} cancelled"]

    def nightly(self, day):
        over = [hold for hold in self.holds if hold["status"] == "ready" and hold["until"] < day]
        for hold in over:
            hold["status"] = "lapsed"
            self.hand_on(hold["barcode"], day)
        return [f"hold {hold['id']} lapsed" for hold in over]

    def changed(self, places, day):
        """On this day these places aren't open any more, or never were. Returns how many loans got another day."""
        moved = [loan for loan in self.loans if loan["at"] in places and loan["due"] == day and not loan["back"]]
        for loan in moved:
            loan["due"] = self.after(loan["at"], day, 1)
        for hold in self.holds:
            if hold["status"] == "ready" and hold["pickup"] in places:
                self.keep(hold)
        return len(moved)

    def close(self, day, reason, branch=None):
        if branch is not None and branch not in BRANCHES or (day, None) in self.closed or (day, branch) in self.closed:
            return None
        self.closed.add((day, branch))
        self.known = {}
        return [f"closed on {day}, {self.changed([branch] if branch else [*BRANCHES, *self.stops], day)} loans moved"]

    # The van

    def import_stops(self, rows):
        """Rows that are known to be right."""
        for code, name, first, weeks, arrives, leaves in rows:
            self.stops[code] = {"name": name, "first": first, "weeks": weeks, "times": (arrives, leaves), "changes": {}}
        return [f"{len(rows)} stops added"]

    def change_visit(self, code, day, new_day):
        planned = self.planned(code) if code in self.stops else {}
        if day not in planned or new_day and (new_day in planned or (new_day, None) in self.closed):
            return None
        self.stops[code]["changes"][planned[day]] = new_day
        self.known = {}
        moved = self.changed([code], day)
        return [f"{code} visited on {new_day} instead of {day}, {moved} loans moved" if new_day else f"{code} not visited on {day}, {moved} loans moved"]

    def visits_from(self, code, day, count=6):
        if code not in self.stops:
            return None
        return [f"{d}  {'-'.join(self.stops[code]['times'])}" for d in self.visits(code) if d >= day][:count]

    def van(self, day):
        out = []
        for code, stop in sorted(self.stops.items(), key=lambda s: s[1]["times"]):
            if not self.is_open(code, day):
                continue
            out.append(f"{'-'.join(stop['times'])}  {code}  {stop['name']}")
            for h in sorted(self.holds, key=lambda h: h["barcode"]):
                if h["pickup"] == code and h["status"] == "ready" and h["since"] < day <= h["until"]:
                    out.append(f"  hand out  {h['barcode']}  {h['reader']}  {self.readers[h['reader']]}")
            for loan in sorted(self.loans, key=lambda l: (l["due"], l["barcode"])):
                if loan["at"] == code and not loan["back"] and loan["due"] <= day:
                    out.append(f"  due back  {self.line(loan)}")
        return out or [f"no visits on {day}"]

    # Lists

    def line(self, loan):
        return f"{loan['barcode']}  {loan['reader']}  {self.readers[loan['reader']]}  due {loan['due']}"

    def letter_days(self, loan):
        if loan["at"] in self.stops:
            return {plus(self.after(loan["at"], loan["due"], 1), 1): "first", plus(self.after(loan["at"], loan["due"], 3), 1): "last"}
        return {plus(loan["due"], 7): "first", plus(loan["due"], 28): "last"}

    def letters(self, day):
        rows = [(loan["barcode"], self.letter_days(loan).get(day), loan) for loan in self.loans if not loan["back"]]
        return [f"{which}  {self.line(loan)}" for _, which, loan in sorted((r for r in rows if r[1]), key=lambda r: r[0])]

    def overdue(self, day):
        return [self.line(l) for l in sorted(self.loans, key=lambda l: (l["due"], l["barcode"])) if not l["back"] and l["due"] < day]

    def loans_of(self, reader):
        return [f"{l['barcode']}  due {l['due']}  {self.copies[l['barcode']][2]}"
                for l in sorted(self.loans, key=lambda l: (l["due"], l["barcode"])) if not l["back"] and l["reader"] == reader]

    def holds_at(self, place):
        if not self.place(place):
            return None
        return [f"{h['id']}  {h['status']}  {h['barcode']}  {h['reader']}" + (f"  until {h['until']}" if h["status"] == "ready" else "")
                for h in self.holds if h["pickup"] == place and h["status"] in ("waiting", "ready")]

    def branches(self):
        return [f"{code}  {name}  {' '.join(WEEKDAYS[d] for d in on)}" for code, (name, on) in BRANCHES.items()]

    def stock(self):
        return [f"{code}  {name}  {sum(c[1] == code for c in self.copies.values())}" for code, (name, _) in BRANCHES.items()]

    def year(self, year):
        count = [loan["at"] for loan in self.loans if loan["on"][:4] == str(year)]
        lines = [f"{name}  {count.count(code)}" for code, (name, _) in BRANCHES.items()]
        return lines + ([f"Mobile library  {sum(at in self.stops for at in count)}"] if self.stops else [])
