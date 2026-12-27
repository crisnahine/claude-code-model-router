"""The API without its HTTP part: a method, a path and parameters go in, and what becomes JSON comes out."""
from slipway import billing, jobs, paging
from slipway.errors import ApiError, bad, missing
from slipway.lists import LISTS


class Api:
    def __init__(self, db, clock):
        """`clock` is called without arguments and returns the local time as a datetime."""
        self.db = db
        self.clock = clock

    def get(self, path, params=None):
        params = params or {}
        name, _, number = path.strip("/").partition("/")
        if name in LISTS and not number:
            return paging.page(self.db, name, params)
        if name == "jobs":
            return jobs.get(self.db, _number(number))
        if name in LISTS:
            row = self.db.execute(f"SELECT * FROM {name} WHERE number = ?", (_number(number),)).fetchone()
            if row is None:
                raise missing(name[:-1], number)
            found = dict(row)
            if name == "customers":
                found["owed"] = billing.owed(self.db, found["number"])
            return found
        raise ApiError(404, "not_found", f"There is nothing at /{path.strip('/')}.")

    def post(self, path, data):
        """jobs, jobs/{number}/{status,due,hours,parts,invoice} and invoices/{number}/{paid,credit}."""
        parts = path.strip("/").split("/")
        now = self.clock()
        try:
            if parts == ["jobs"]:
                return {"number": jobs.enter(self.db, now, data["customer"], data["boat"], data["work"], data.get("due"))}
            if len(parts) == 3 and parts[0] == "jobs":
                return self._job(now, _number(parts[1]), parts[2], data)
            if len(parts) == 3 and parts[0] == "invoices" and parts[2] == "paid":
                billing.pay(self.db, data.get("day") or now.date().isoformat(), _number(parts[1]))
                return {}
            if len(parts) == 3 and parts[0] == "invoices" and parts[2] == "credit":
                return {"number": billing.credit(self.db, now, _number(parts[1]))}
        except KeyError as key:
            raise bad("missing_field", f"The field {key.args[0]} is missing.") from None
        raise ApiError(404, "not_found", f"There is nothing at /{path.strip('/')}.")

    def _job(self, now, number, what, data):
        if what == "status":
            jobs.set_status(self.db, now, number, data["status"])
        elif what == "due":
            jobs.move(self.db, number, data["due"])
        elif what == "hours":
            jobs.add_hours(self.db, number, data["quarters"])
        elif what == "parts":
            jobs.use_part(self.db, number, data["part"], data["count"])
        elif what == "invoice":
            return {"number": billing.issue(self.db, now, number)}
        else:
            raise ApiError(404, "not_found", f"A job has no {what}.")
        return {}


def _number(text):
    if not text.isdecimal() or len(text) > 9:
        raise ApiError(404, "not_found", f"{text!r} isn't a number.")
    return int(text)
