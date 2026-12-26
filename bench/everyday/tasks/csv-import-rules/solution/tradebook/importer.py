"""Takes a branch's file into the register. docs/import-rules.md has the rules and docs/error-report.md the result."""
from tradebook import reader, refs, rules, tables
from tradebook.reader import is_clear, is_empty
from tradebook.record import FIELDS
from tradebook.rules import Refused

CAN_BE_EMPTY = ("email", "phone", "vat_id", "closed_on", "parent_ref")
MUST_BE_GIVEN = ("name", "street", "postcode", "city", "country")
NEEDS = {"postcode": ("country",), "email": ("invoice_by",), "phone": ("country",), "vat_id": ("type", "country"),
         "credit_limit": ("type",), "payment_days": ("type", "credit_limit"), "closed_on": ("customer_since",)}
# Each field comes after those it needs.
ORDER = ("name", "type", "street", "country", "postcode", "city", "phone", "vat_id", "currency", "credit_limit",
         "payment_days", "invoice_by", "email", "customer_since", "closed_on", "parent_ref")


def says_something(cell):
    return not is_empty(cell) and not is_clear(cell)


class RowCheck:
    """One row, laid over the customer in the register or over a new one."""

    def __init__(self, job, row):
        self.job = job
        self.row = row
        self.problems = {}  # field -> code
        self.ref = rules.compact(row.cells["ref"]) if not row.too_long else ""
        if not refs.has_shape(self.ref):
            self.ref = ""
        self.old = job.store.get(self.ref)

    @property
    def rejected(self):
        texts = tables.problem_texts()
        return any(texts[code]["severity"] == "error" for code in self.problems.values())

    def cell(self, field):
        return self.row.cells.get(field, "")

    def check(self):
        if self.row.too_long:
            self.problems[""] = "too_many_cells"
            return
        code = self._wrong_ref()
        if code:
            self.problems["ref"] = code
            return
        self.record = dict(self.old or self._blank())
        for field in ORDER:
            if any(needed in self.problems for needed in NEEDS.get(field, ())):
                continue
            try:
                self._take(field)
            except Refused as why:
                self.problems[field] = why.code
        self._defaults()

    def _wrong_ref(self):
        """The code of what is wrong with the number, or None."""
        cell, seen = self.cell("ref"), self.job.first_rows
        if not says_something(cell):
            return "required"
        if not self.ref:
            return "bad_ref"
        branch = tables.branches().get(self.ref[:2])
        if branch is None:
            return "unknown_branch"
        if refs.check_digit(self.ref[:2], self.ref[2:6]) != self.ref[6]:
            return "bad_check_digit"
        if seen[self.ref] is not self:
            return "duplicate_ref"
        if self.old is None and not branch["open"]:
            return "closed_branch"
        return None

    def _blank(self):
        blank = dict.fromkeys(FIELDS, "")
        blank.update(ref=self.ref, type="company", credit_limit=0, payment_days=30,
                     customer_since=self.job.today.isoformat())
        return blank

    def _defaults(self):
        """What a new customer has that depends on its other fields."""
        if not self.record["currency"] and self.record["country"]:
            self.record["currency"] = tables.countries()[self.record["country"]]["currency"]
        if not self.record["invoice_by"]:
            self.record["invoice_by"] = "email" if self.record["email"] else "post"

    def _take(self, field):
        """Put what the cell says into the record and check the record's value."""
        cell, record = self.cell(field), self.record
        given = says_something(cell)
        if is_clear(cell):
            if field not in CAN_BE_EMPTY:
                raise Refused("cannot_clear")
            record[field] = ""
        if given:
            try:
                record[field] = self._read(field, cell)
            except Refused as why:
                if why.code != "bad_phone":
                    raise
                self.problems[field] = why.code
        self._check(field)

    def _read(self, field, cell):
        record = self.record
        if field in ("name", "street"):
            return rules.text(cell, 60)
        if field == "city":
            return rules.text(cell, 40)
        if field == "type":
            return rules.one_of(cell, ("company", "person"))
        if field == "invoice_by":
            return rules.one_of(cell, ("email", "post"))
        if field == "currency":
            return rules.one_of(cell, rules.CURRENCIES, str.upper)
        if field == "payment_days":
            return int(rules.one_of(cell, rules.TERMS))
        if field == "credit_limit":
            return rules.amount(cell, self.job.separator)
        if field in ("customer_since", "closed_on"):
            return rules.day(cell)
        if field in ("postcode", "phone"):
            return getattr(rules, field)(cell, record["country"])
        if field in ("vat_id", "parent_ref"):
            return rules.compact(cell)
        return getattr(rules, field)(cell)

    def _check(self, field):
        """The rules that hold for a value wherever it comes from."""
        record = self.record
        value = record[field]
        if field in MUST_BE_GIVEN and not value:
            raise Refused("required")
        if field == "postcode":
            record[field] = rules.postcode(value, record["country"])
        elif field == "email" and not value and record["invoice_by"] == "email":
            raise Refused("email_needed")
        elif field == "vat_id":
            if value:
                rules.vat_id(value, record["country"])
            elif rules.needs_vat_id(record["type"], record["country"]):
                raise Refused("vat_needed")
        elif field == "credit_limit" and value > rules.MOST_CREDIT[record["type"]]:
            raise Refused("over_limit")
        elif field == "payment_days" and value == 60:
            if record["type"] != "company" or record["credit_limit"] < rules.CREDIT_FOR_60_DAYS:
                raise Refused("terms_not_allowed")
        elif field == "customer_since" and value > self.job.today.isoformat():
            raise Refused("date_in_future")
        elif field == "closed_on" and value and value < record["customer_since"]:
            raise Refused("closed_too_early")
        elif field == "parent_ref" and value:
            self._check_parent(value)

    def _check_parent(self, parent):
        if not refs.has_shape(parent):
            raise Refused("bad_ref")
        if parent == self.ref:
            raise Refused("own_parent")
        row = self.job.first_rows.get(parent)
        if row is None and parent not in self.job.store:
            raise Refused("unknown_parent")
        if self._has_parent(parent, row):
            raise Refused("parent_has_parent")
        if self.ref in self.job.parents:
            raise Refused("is_a_parent")

    def _has_parent(self, parent, row):
        cell = row.cell("parent_ref") if row else ""
        if not is_empty(cell):
            return not is_clear(cell)
        known = self.job.store.get(parent)
        return bool(known and known["parent_ref"])

    def check_parents_row(self):
        """The last rule, once every row was checked: a new parent whose row was rejected."""
        if self.row.too_long or "ref" in self.problems or "parent_ref" in self.problems:
            return
        row = self.job.first_rows.get(self.record["parent_ref"])
        if row and row.old is None and row.rejected:
            self.problems["parent_ref"] = "parent_rejected"


class Job:
    """One import: the rows, and what they need to know of each other."""

    def __init__(self, sheet, store, today):
        self.store = store
        self.today = today
        self.separator = sheet.separator
        self.parents = {record["parent_ref"] for record in store.all() if record["parent_ref"]}
        self.rows = [RowCheck(self, row) for row in sheet.rows]
        self.first_rows = {}
        for row in self.rows:
            if row.ref:
                self.first_rows.setdefault(row.ref, row)
        for row in self.rows:
            row.check()
        for row in self.rows:
            row.check_parents_row()


def _problem(line, ref, column, code, value):
    return {"line": line, "ref": ref, "column": column, "severity": tables.problem_texts()[code]["severity"], "code": code,
            "value": value}


def import_file(data, store, today):
    """Read the bytes of a file into the store and say what became of each row."""
    sheet = reader.read(data)
    result = {"status": "refused", "rows": len(sheet.rows), "created": [], "updated": [], "unchanged": [], "rejected": 0,
              "problems": [_problem(line, "", field, code, value) for line, field, code, value in sheet.problems]}
    if sheet.refused:
        return result
    job = Job(sheet, store, today)
    for row in job.rows:
        for field in sorted(row.problems, key=lambda field: FIELDS.index(field) if field else -1):
            result["problems"].append(_problem(row.row.line, row.ref, field, row.problems[field],
                                               row.cell(field) if field else ""))
    result["rejected"] = sum(row.rejected for row in job.rows)
    if result["rejected"] * 5 > len(job.rows):
        result["problems"].insert(0, _problem(0, "", "", "too_many_rejected", f"{result['rejected']}/{len(job.rows)}"))
        return result
    result["status"] = "imported"
    for row in job.rows:
        if row.rejected:
            continue
        if row.record == row.old:
            result["unchanged"].append(row.ref)
            continue
        store.put(dict(row.record, updated_on=today.isoformat()))
        result["updated" if row.old else "created"].append(row.ref)
    return result
