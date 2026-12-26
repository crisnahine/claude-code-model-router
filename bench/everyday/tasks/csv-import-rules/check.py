"""Pass when the work's importer does with every file what docs/import-rules.md and docs/error-report.md say: the same result, the
same problems in the same order, the same register, the same report file, and all that with other tables in data/ too. The shipped
tests must be there as they were and pass, and so must tests of the work's own.

drive.py runs the files through the work. The model below reads the same files by the same pages, and the two must agree."""
import ast
import base64
import csv
import datetime
import importlib.util
import io
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
TODAY = "2026-03-07"
FIELDS = ["ref", "name", "type", "street", "postcode", "city", "country", "email", "phone", "vat_id", "currency", "credit_limit",
          "payment_days", "invoice_by", "customer_since", "closed_on", "parent_ref", "updated_on"]


def read_tables(folder):
    """The tables of a data/ folder, for all that follows."""
    global COUNTRIES, COUNTRY_OF, BRANCHES, TEXTS, HEADINGS

    def rows_of(name):
        with open(folder / name, encoding="utf-8", newline="") as file:
            return list(csv.DictReader(file, delimiter=";"))

    COUNTRIES = {c["code"]: c for c in json.loads((folder / "countries.json").read_text(encoding="utf-8"))}
    COUNTRY_OF = {name.lower(): code for code, c in COUNTRIES.items() for name in c["names"] + [code]}
    BRANCHES = {b["code"]: b for b in rows_of("branches.csv")}
    TEXTS = {t["code"]: t for t in rows_of("problem-texts.csv")}
    HEADINGS = {re.sub(r"[\W_]", "", h["heading"].lower()): h["field"] for h in rows_of("column-names.csv")}


read_tables(SHIPPED / "data")


# The two pages, once more.

def empty(cell):
    return cell.lower() in ("", "-", "n/a")


def said(cell):
    return cell if not empty(cell) and cell.lower() != "<clear>" else ""


def bare(cell):
    return cell.replace(" ", "").replace(".", "").replace("-", "").upper()


def digit(branch, four):
    a, b, c, d = map(int, four)
    return str((10 - (7 * a + 3 * b + c + 7 * d + int(BRANCHES[branch]["number"])) % 10) % 10)


def shaped(text, shape):
    return len(text) == len(shape) and all(
        ch in "0123456789" if s == "9" else "A" <= ch <= "Z" if s == "A" else ch in "0123456789" or "A" <= ch <= "Z" if s == "X" else ch == s
        for ch, s in zip(text, shape))


def euros(cell, separator):
    """Cents, or None."""
    point, comma = (",", ".") if separator == ";" else (".", ",")
    if cell[:1] == "€":
        cell = cell[1:].strip()
    elif cell[-1:] == "€":
        cell = cell[:-1].strip()
    whole, mark, cents = cell.partition(point)
    if mark and not re.match(r"^[0-9]{1,2}$", cents):
        return None
    groups = whole.split(comma)
    if not all(re.match(r"^[0-9]+$", g) for g in groups):
        return None
    if len(groups) > 1 and (len(groups[0]) > 3 or any(len(g) != 3 for g in groups[1:])):
        return None
    return int("".join(groups)) * 100 + int((cents + "00")[:2])


def day(cell):
    m = re.match(r"^(\d{4})-(\d\d)-(\d\d)$", cell, re.A)
    parts = m.groups() if m else None
    if not m:
        m = re.match(r"^(\d\d?)\.(\d\d?)\.(\d{4})$", cell, re.A) or re.match(r"^(\d\d?)/(\d\d?)/(\d{4})$", cell, re.A)
        parts = m.groups()[::-1] if m else None
    try:
        return datetime.date(*map(int, parts)).isoformat() if parts else None
    except ValueError:
        return None


def telephone(cell, country):
    if cell.startswith("+") or cell.startswith("00"):
        cell = cell.replace("(0)", "", 1)
    for mark in " .-/()":
        cell = cell.replace(mark, "")
    if cell.startswith("00"):
        cell = "+" + cell[2:]
    if not cell.startswith("+"):
        c = COUNTRIES[country]
        cell = "+" + c["calling_code"] + (cell[1:] if c["trunk"] and cell.startswith(c["trunk"]) else cell)
    return cell if re.match(r"^\+[0-9]{8,15}$", cell) else None


def vat_problem(number, country):
    c = COUNTRIES[country]
    if number[:2] != c["vat_prefix"]:
        return "vat_country"
    rest = number[2:]
    good = any(shaped(rest, shape) for shape in c["vat_shapes"])
    if good and country == "BE":
        good = 97 - int(rest[:8]) % 97 == int(rest[8:])
    if good and country == "PL":
        good = sum(int(a) * b for a, b in zip(rest, (6, 5, 7, 2, 3, 4, 5, 6, 7))) % 11 == int(rest[9])
    return None if good else "bad_vat_id"


def judge(cells, old, separator, others):
    """(record, field -> code) of a row whose ref is fine. `others` is (parents in the register, rows by ref, register)."""
    ref, found = bare(cells["ref"]), {}
    r = dict(old) if old else dict(dict.fromkeys(FIELDS, ""), ref=ref, type="company", credit_limit=0, payment_days=30, customer_since=TODAY)
    get = lambda field: cells.get(field, "")  # noqa: E731
    for field in cells:
        if get(field).lower() == "<clear>" and field != "ref":
            if field in ("email", "phone", "vat_id", "closed_on", "parent_ref"):
                r[field] = ""
            else:
                found[field] = "cannot_clear"

    def put(field, value, code):
        if field in found:
            return
        if value is None:
            found[field] = code
        else:
            r[field] = value

    for field, longest in (("name", 60), ("street", 60), ("city", 40)):
        if said(get(field)):
            put(field, get(field) if len(get(field)) <= longest else None, "too_long")
        elif not r[field]:
            put(field, None, "required")
    for field, choices in (("type", ("company", "person")), ("invoice_by", ("email", "post"))):
        if said(get(field)):
            put(field, get(field).lower() if get(field).lower() in choices else None, "bad_value")
    if said(get("currency")):
        put("currency", get("currency").upper() if get("currency").upper() in ("CZK", "DKK", "EUR", "GBP", "PLN", "SEK") else None, "bad_value")
    if said(get("country")):
        code = COUNTRY_OF.get(get("country").lower())
        put("country", code if code and COUNTRIES[code]["served"] else None, "not_served" if code else "unknown_country")
    elif not r["country"]:
        put("country", None, "required")
    if "country" not in found:
        c = COUNTRIES[r["country"]]
        text = said(get("postcode")) or r["postcode"]
        if not text:
            put("postcode", None, "required")
        else:
            fits = [s for s in c["postcode_shapes"] if shaped(bare(text), s.replace(" ", "").replace("-", ""))]
            if fits:
                left = list(bare(text))
                put("postcode", "".join(s if s in " -" else left.pop(0) for s in fits[0]), "")
            else:
                put("postcode", None, "bad_postcode")
        if said(get("phone")):
            number = telephone(get("phone"), r["country"])
            put("phone", number, "bad_phone")
        if "type" not in found:
            if said(get("vat_id")):
                r["vat_id"] = bare(get("vat_id"))
            if r["vat_id"]:
                problem = vat_problem(r["vat_id"], r["country"])
                if problem:
                    found["vat_id"] = problem
            elif r["type"] == "company" and c["eu"] and r["country"] != "NL":
                found["vat_id"] = "vat_needed"
        if not r["currency"]:
            r["currency"] = c["currency"]
    if "postcode" in found and "country" in found:
        del found["postcode"]
    if "type" in found:
        found.pop("credit_limit", None)
        found.pop("payment_days", None)
    else:
        if said(get("credit_limit")):
            put("credit_limit", euros(get("credit_limit"), separator), "bad_amount")
        if "credit_limit" not in found and r["credit_limit"] > (25000000 if r["type"] == "company" else 500000):
            found["credit_limit"] = "over_limit"
        if "credit_limit" in found:
            found.pop("payment_days", None)
        else:
            if said(get("payment_days")):
                put("payment_days", int(get("payment_days")) if get("payment_days") in ("0", "14", "30", "60") else None, "bad_value")
            if "payment_days" not in found and r["payment_days"] == 60 and (r["type"] == "person" or r["credit_limit"] < 500000):
                found["payment_days"] = "terms_not_allowed"
    if "invoice_by" not in found:
        if said(get("email")):
            match = re.match(r"^([^@\s]+)@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)$", get("email"))
            put("email", match.group(1) + "@" + match.group(2).lower() if match else None, "bad_email")
        if "email" not in found:
            r["invoice_by"] = r["invoice_by"] or ("email" if r["email"] else "post")
            if r["invoice_by"] == "email" and not r["email"]:
                found["email"] = "email_needed"
    if said(get("customer_since")):
        put("customer_since", day(get("customer_since")), "bad_date")
    if "customer_since" not in found and r["customer_since"] > TODAY:
        found["customer_since"] = "date_in_future"
    if "customer_since" not in found:
        if said(get("closed_on")):
            put("closed_on", day(get("closed_on")), "bad_date")
        if "closed_on" not in found and r["closed_on"] and r["closed_on"] < r["customer_since"]:
            found["closed_on"] = "closed_too_early"
    if said(get("parent_ref")):
        r["parent_ref"] = bare(get("parent_ref"))
    if r["parent_ref"]:
        code = parent_problem(r["parent_ref"], ref, others)
        if code:
            found["parent_ref"] = code
    return r, found


def parent_problem(parent, ref, others):
    with_children, by_ref, register = others
    if not re.match(r"^[A-Z]{2}[0-9]{5}$", parent):
        return "bad_ref"
    if parent == ref:
        return "own_parent"
    if parent not in register and parent not in by_ref:
        return "unknown_parent"
    cell = by_ref.get(parent, {}).get("parent_ref", "")
    has = bool(said(cell)) if not empty(cell) else bool(register.get(parent, {}).get("parent_ref"))
    if has:
        return "parent_has_parent"
    return "is_a_parent" if ref in with_children else None


def parse(text, separator):
    """(line, cells) of the rows that aren't skipped."""
    out, line = [], 1
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=separator)
    for cells in reader:
        cells = [" ".join(c.split()) for c in cells]
        if any(not empty(c) for c in cells):
            out.append((line, cells))
        line = reader.line_num + 1
    return out


def expected(data, records):
    """What the pages ask for: (result, register)."""
    register = {r["ref"]: r for r in records}
    result = {"status": "refused", "rows": 0, "created": [], "updated": [], "unchanged": [], "rejected": 0, "problems": []}

    def report(line, ref, column, code, value=""):
        result["problems"].append({"line": line, "ref": ref, "column": column, "severity": TEXTS[code]["severity"], "code": code, "value": value})

    try:
        text = data.decode("utf-8")
        text = text[1:] if text[:1] == "\ufeff" else text
    except UnicodeDecodeError:
        try:
            text = data.decode("cp1252")
        except UnicodeDecodeError:
            report(0, "", "", "encoding")
            return result, records
    parsed = [(parse(text, s), s) for s in ";,\t"]
    lines, separator = max(parsed, key=lambda p: len(p[0][0][1]) if p[0] else 0)
    if not lines:
        report(0, "", "", "no_header")
        return result, records
    (head, headings), rows = lines[0], lines[1:]
    columns, refused = [], False
    for heading in headings:
        field = "" if empty(heading) else HEADINGS.get(re.sub(r"[\W_]", "", heading.lower()), "")
        if field and field in columns:
            report(head, "", field, "duplicate_column", heading)
            refused = True
        elif not field and not empty(heading):
            report(head, "", "", "unknown_column", heading)
        columns.append(field)
    if "ref" not in columns:
        report(head, "", "ref", "missing_column")
        refused = True
    if refused:
        return result, records
    result["rows"] = len(rows)
    table, by_ref = [], {}
    for line, cells in rows:
        if any(not empty(c) for c in cells[len(columns):]):
            table.append((line, None, ""))
            continue
        cells = {field: cell for field, cell in zip(columns, cells + [""] * len(columns)) if field}
        ref = bare(cells["ref"]) if re.match(r"^[A-Z]{2}[0-9]{5}$", bare(cells["ref"])) else ""
        table.append((line, cells, ref))
        if ref:
            by_ref.setdefault(ref, cells)
    others = {r["parent_ref"] for r in records if r["parent_ref"]}, by_ref, register
    judged = []
    for line, cells, ref in table:
        record, found = None, {}
        if cells is None:
            found = {"": "too_many_cells"}
        else:
            branch = ref[:2]
            if not said(cells["ref"]):
                found = {"ref": "required"}
            elif not ref:
                found = {"ref": "bad_ref"}
            elif branch not in BRANCHES:
                found = {"ref": "unknown_branch"}
            elif digit(branch, ref[2:6]) != ref[6]:
                found = {"ref": "bad_check_digit"}
            elif by_ref[ref] is not cells:
                found = {"ref": "duplicate_ref"}
            elif ref not in register and BRANCHES[branch]["status"] == "closed":
                found = {"ref": "closed_branch"}
            else:
                record, found = judge(cells, register.get(ref), separator, others)
        judged.append((line, cells, ref, record, found))
    wrong = lambda found: any(TEXTS[code]["severity"] == "error" for code in found.values())  # noqa: E731
    bad_new = {ref for _, cells, ref, _, found in judged if ref and by_ref[ref] is cells and ref not in register and wrong(found)}
    for _, _, _, record, found in judged:
        if record and "parent_ref" not in found and record["parent_ref"] in bad_new:
            found["parent_ref"] = "parent_rejected"
    result["rejected"] = sum(wrong(found) for *_, found in judged)
    refused = result["rejected"] * 5 > len(rows)
    if refused:
        result["problems"].insert(0, {"line": 0, "ref": "", "column": "", "severity": "error", "code": "too_many_rejected",
                                      "value": f"{result['rejected']}/{len(rows)}"})
    after = dict(register)
    for line, cells, ref, record, found in judged:
        for field in [""] + FIELDS:
            if field in found:
                report(line, ref, field, found[field], cells.get(field, "") if field else "")
        if refused or wrong(found):
            continue
        if ref not in register:
            result["created"].append(ref)
        elif record == register[ref]:
            result["unchanged"].append(ref)
            continue
        else:
            result["updated"].append(ref)
        after[ref] = dict(record, updated_on=TODAY)
    if not refused:
        result["status"] = "imported"
    return result, [after[ref] for ref in sorted(after)]


# The files.

def number(branch, n):
    return f"{branch}{n:04d}{digit(branch, f'{n:04d}')}"


ZW = [number("ZW", n) for n in range(200, 260)]
HEADS = {"ref": "Klantnr.", "name": "Naam", "type": "Type", "street": "Adres", "postcode": "Postcode", "city": "Plaats", "country": "Land", "email": "E-mail",
         "phone": "Telefoon", "vat_id": "BTW-nr", "currency": "Valuta", "credit_limit": "Limit", "payment_days": "Terms", "invoice_by": "Factuur per",
         "customer_since": "Klant sinds", "closed_on": "Closed on", "parent_ref": "Hoofdklant"}
GOOD = {"ref": "", "name": "Tegelzaak Postma", "street": "Kerkstraat 8", "postcode": "8011 AB", "city": "Zwolle", "country": "NL"}


def quoted(text, separator):
    return '"' + text.replace('"', '""') + '"' if any(m in text for m in (separator, '"', "\n", "\r")) else text


def lay(rows, columns=None, separator=";", end="\r\n", heads=None):
    """A file of rows (field -> text). The columns are the fields of all rows, in the order of the record."""
    columns = columns or [f for f in FIELDS if any(f in row for row in rows)]
    head = [(heads or HEADS).get(f, f) for f in columns]
    return "".join(separator.join(quoted(c, separator) for c in line) + end for line in [head] + [[row.get(f, "") for f in columns] for row in rows])


def new(n, **cells):
    return dict(GOOD, ref=ZW[n], **cells) if not set(cells) & set(GOOD) else dict(dict(GOOD, ref=ZW[n]), **cells)


def padded(rows, times=5):
    """The rows, and so many good ones that the file isn't refused."""
    count = len(rows)
    return rows + [dict(GOOD, ref=number("UT", 700 + n), name=f"Badkamers {n}") for n in range(count * times)]


def known(n, **changes):
    record = dict(dict.fromkeys(FIELDS, ""), ref=ZW[n], name="Schildersbedrijf Kuipers", type="company", street="Molenlaan 3", postcode="8261 CD", city="Kampen",
                  country="NL", email="info@kuipers.example", phone="+31384210066", vat_id="NL859123456B01", currency="EUR", credit_limit=750000, payment_days=60,
                  invoice_by="email", customer_since="2020-02-03", updated_on="2025-04-01")
    record.update(changes)
    return record


BE_FIRM = {"country": "BE", "postcode": "2000", "city": "Antwerpen", "vat_id": "BE0525458304"}


def values(field, *texts, **more):
    """Rows that differ in one cell."""
    return [new(n, **dict(more, **{field: text})) for n, text in enumerate(texts)]


def directed():
    """name -> (bytes, register)"""
    out = {}

    def add(name, content, register=(), encoding="utf-8"):
        out[name] = (content if isinstance(content, bytes) else content.encode(encoding), list(register))

    accents = [new(0, name="Badkamers Žižek", city="Curaçao"), new(1, name="Café Ünal  B.V. ")]
    add("UTF-8", lay(accents))
    add("a byte order mark", "\ufeff" + lay(accents))
    add("Windows-1252", lay([new(0, name="Fliesen Köster – Söhne", city="Köln"), new(1)]), encoding="cp1252")
    add("no known encoding", b"Ref;Naam\r\n" + ZW[0].encode() + b";Caf\x81\xe9\r\n")
    add("an empty file", b"")
    add("a file of blanks", "\r\n   \r\n\r\n - \r\n")
    rows = [new(0, name='Bouw "De Hoek"; en meer'), new(1, name="Eerste\r\nTweede regel", street="Kade 1"), new(2, city="Den\u00a0Haag\t "), new(3)]
    add("semicolons", lay(padded(rows), end="\n"))
    add("commas", lay(padded([dict(r, credit_limit="1,250.50") for r in rows]), separator=","))
    add("tabs", lay(padded([dict(r, credit_limit="1,250.5") for r in rows]), separator="\t"))
    add("the separator by the header", 'Naam;"Adres, met nummer, en meer";Klantnr\r\nA;b;' + ZW[0] + "\r\n")
    add("a comma in every heading", lay([new(0, credit_limit="1.250,00")], heads=dict(HEADS, name="Naam,", street="Adres,", city="Plaats,", ref="Ref,")))
    text = lay([new(n) for n in range(6)] + [new(6, postcode="80"), new(7, phone="?")], end="\n").split("\n")
    add("skipped rows and line numbers", "\n;;;;;\n" + "\n".join(text[:3] + ["", " ; - ;;n/a;N/A;"] + text[3:]))
    add("a line break above a wrong row", lay([new(0, name="Een\nTwee\r\nDrie"), new(1, city=""), new(2, name="Een\nTwee", city="", street="Kade\n1")] + [new(n) for n in range(3, 13)]))
    add("headings", lay([dict(new(0), extra="x", more="", **{"": "?"})], columns=["extra", "ref", "", "name", "street", "more", "postcode", "city", "country"],
                        heads={"extra": "Opmerking", "more": "x-Mas", "": " - ", "ref": "KUNDEN-NR", "name": "firma", "street": "Straße und  Hausnummer:", "postcode": "p.l.z.",
                               "city": "Ort", "country": "LAND"}))
    add("two columns of a field", "Ref;Naam;Tel;Firma;Kleur;Telefoon;Customer name\r\n" + ZW[0] + ";a;b;c;d;e;f\r\n")
    add("no number and two of a field", "Naam;Ort;Kleur;Stadt\r\na;b;c;d\r\n")
    add("no number", "Naam;Ort\r\na;b\r\n")
    add("a header alone", "Klantnr;Naam\r\n")
    head, *body = lay(padded([new(n) for n in range(6)])).split("\r\n")
    body[0] += ";;-; n/a"
    body[1] += ";x"
    body[2] = ZW[2] + ";" + "Kort"
    body[3] = body[1].replace("Tegelzaak", "Tweede").rstrip("x").rstrip(";")
    add("too many cells and too few", "\r\n".join([head] + body))
    many = padded([dict(new(0), parent_ref=ZW[1]), dict(new(1), parent_ref=""), dict(new(2), parent_ref=ZW[3])])
    head, *body = lay(many).split("\r\n")
    body[1] += ";oops"
    add("a parent with too many cells", "\r\n".join([head] + body))

    refs = [ZW[0].lower(), "ZW 0201-" + ZW[1][6], f"z.w.{ZW[2][2:]}", "", "-", "<clear>", "ZW123", "Z101045", "QQ12345", "XX", ZW[3][:6] + str((int(ZW[3][6]) + 1) % 10), ZW[0], number("EN", 77),
            number("LI", 3), number("EN", 13)]
    add("customer numbers", lay(padded([dict(GOOD, ref=ref, email="nope" if n in (3, 6, 8, 10, 11, 12) else "") for n, ref in enumerate(refs)])), [known(0, ref=number("EN", 13))])
    add("a number twice", lay(padded([new(0, city=""), new(0), dict(new(1), name="Eerste"), dict(new(1), name="Tweede"), new(1)])))
    add("clear and nothing", lay(padded([
        {"ref": ZW[0], "phone": "<clear>", "vat_id": "<CLEAR>", "email": "<clear>", "invoice_by": "post"}, {"ref": ZW[1], "email": "<clear>"}, {"ref": ZW[2], "name": "<clear>"},
        {"ref": ZW[3], "credit_limit": "<clear>", "payment_days": "<clear>"}, {"ref": ZW[4], "closed_on": "<Clear>", "parent_ref": "<clear>"}, {"ref": ZW[5], "country": "<clear>", "postcode": "x"},
        {"ref": ZW[6], "name": "-", "phone": "N/A"}, dict(new(7), email="<clear>", phone="<clear>", currency="<clear>"), {"ref": ZW[8], "type": "<clear>", "customer_since": "<clear>"}])),
        [known(0), known(1), known(2), known(3), known(4, closed_on="2025-12-31", parent_ref=ZW[6]), known(5), known(6), known(8)])
    add("what must be there", lay(padded([{"ref": ZW[n], **{k: v for k, v in GOOD.items() if k not in ("ref", gone)}} for n, gone in enumerate(["name", "street", "postcode", "city", "country"])]
                                         + [{"ref": ZW[5]}, {"ref": ZW[6], "name": "Nieuwe naam"}])), [known(6)])
    add("lengths", lay(padded([new(0, name="a" * 60), new(1, name="a" * 61), new(2, street="b" * 60), new(3, street="b" * 61), new(4, city="ö" * 40), new(5, city="ö" * 41),
                               new(6, name="a" * 30 + "    " + "b" * 29)])))
    add("types", lay(padded(values("type", "Company", "PERSON", "firma", "persoon", "-"))))
    add("countries", lay(padded([new(n, country=c, postcode=p, vat_id=v) for n, (c, p, v) in enumerate([
        ("belgië", "2000", "BE0525458304"), ("ÖSTERREICH", "1010", "ATU12345678"), ("Uk", "m1 1ae", ""), ("Greece", "104 31", "EL123456789"), ("Schweiz", "8001", ""), ("us", "10001", ""),
        ("EL", "10431", "EL123456789"), ("Atlantis", "??", "x"), ("nl", "1012-ab", ""), ("The  Netherlands", "1012ab", "")])])))
    codes = [("GB", c) for c in ("M1 1AE", "m601nw", "CR2 6XH", "DN55 1PT", "w1a-1hq", "EC1A 1BB", "ECC1 1BB", "M11AEE", "1M1 1AE")] + [("NL", c) for c in ("8011ab", "8011  AB", "80 11 a.b", "8011", "8011 A8", "80111 AB")] + [
        ("PL", c) for c in ("61-147", "61147", "61 147", "6-1147", "611470")] + [("PT", "1100148"), ("SE", "11122"), ("CZ", "110-00"), ("DK", "2100"), ("DE", "D-80331"), ("DE", "80331"), ("IE", "d02x285"), ("IE", "D6WXH91"), ("IE", "0D2X285")]
    vat = {"PL": "PL1234563218", "PT": "PT123456789", "SE": "SE556012579001", "CZ": "CZ12345678", "DK": "DK12345678", "DE": "DE123456789", "IE": "IE1234567WA"}
    add("postcodes", lay(padded([new(n, country=c, postcode=p, vat_id=vat.get(c, "")) for n, (c, p) in enumerate(codes)])))
    mails = ["Jan.de+Vries@Example.COM", "a@b.c", "a@b", "@b.example", "a@@b.example", "a@b@c.example", "jan de@b.example", "jan@bad domein.nl", "a@b..nl", "a@.nl", "a@b.example.", "ü@b-c.example", "a@bé.example", "a@b_c.example", "info(at)b.nl", "<a@b.example>"]
    add("e-mail addresses", lay(padded(values("email", *mails))))
    add("invoices by e-mail", lay(padded([
        new(0, invoice_by="E-mail"), new(1, invoice_by="EMAIL"), new(2, invoice_by="email", email="a@b.example"), new(3, email="a@b.example"), new(4, email="a@b.example", invoice_by="Post"), new(5),
        new(6, invoice_by="fax", email="wrong"), {"ref": ZW[7], "email": "<clear>"}, {"ref": ZW[8], "email": "<clear>", "invoice_by": "post"}, {"ref": ZW[9], "email": "new@b.example"},
        {"ref": ZW[10], "invoice_by": "email"}])), [known(7), known(8), known(9, email="", invoice_by="post"), known(10, email="", invoice_by="post")])
    phones = ["038 421 00 66", "038-4210066", "(038) 421.00.66", "+31 (0)38 421 00 66", "0031 (0)38/4210066", "0031384210066", "384210066", "+49 40 3178220", "+31 38", "038 421 00 66 ext 5", "?", "+", "+31384210066123456", "06-12 34 56 78",
              "0800 1234", "(0)38 421 00 66", "+31+38421006"]
    add("telephone numbers", lay(padded(values("phone", *phones))))
    abroad = [("DE", "80331", "040/3178-220", "DE123456789"), ("IT", "20121", "02 1234 5678", "IT12345678901"), ("DK", "2100", "33 12 34 56", "DK12345678"), ("IE", "D02 X285", "(01) 234 5678", "IE1234567W"),
              ("GB", "M1 1AE", "+44 (0)161 234 5678", ""), ("PL", "61-147", "61 852 00 11", "PL1234563218"), ("LU", "1009", "0049 (0) 40 1234567", "LU12345678")]
    add("telephone numbers abroad", lay(padded([new(n, country=c, postcode=p, phone=t, vat_id=v) for n, (c, p, t, v) in enumerate(abroad)])))
    add("a telephone number that can't be read", lay(padded([{"ref": ZW[0], "phone": "geheim"}, {"ref": ZW[1], "phone": "geheim", "city": "Dalfsen"}, new(2, phone="geheim"), new(3, phone="geheim", country="??"),
                                                             new(4, phone="geheim", city="")])), [known(0), known(1)])
    vats = [("BE", "2000", "BE0525458304"), ("BE", "2000", "be 0525.458.304"), ("BE", "2000", "BE0525458305"), ("BE", "2000", "BE525458304"), ("BE", "2000", ""), ("PL", "61-147", "PL 123-456-32-18"), ("PL", "61-147", "PL1234563219"),
            ("PL", "61-147", "1234563218"), ("PL", "61-147", "PL1234567890"), ("DE", "80331", "DE123456789"), ("DE", "80331", "DE12345678"), ("DE", "80331", "NL859123456B01"), ("GR", "10431", "GR123456789"), ("GR", "10431", "EL123456789"),
            ("NL", "8011 AB", ""), ("NL", "8011 AB", "NL859123456B01"), ("NL", "8011 AB", "NL859123456A01"), ("GB", "M1 1AE", ""), ("GB", "M1 1AE", "GB12345678"), ("FR", "75001", "FRXX123456789"), ("FR", "75001", "FR 40 303 265 045"),
            ("AT", "1010", "ATU12345678"), ("AT", "1010", "AT012345678"), ("ES", "28001", "ESX1234567X"), ("ES", "28001", "ES12345678"), ("DE", "80331", "-"), ("BE", "2000", "BE0970000097"),
            ("BE", "2000", "BE0970000000")]
    add("VAT numbers", lay(padded([new(n, country=c, postcode=p, vat_id=v) for n, (c, p, v) in enumerate(vats)])))
    add("VAT numbers of persons", lay(padded([new(0, type="person", country="BE", postcode="2000"), new(1, type="person", country="BE", postcode="2000", vat_id="BE1"), new(2, type="x", country="BE", postcode="2000", vat_id="BE1"),
                                              new(3, type="person", country="xx", vat_id="BE1")])))
    add("currencies", lay(padded(values("currency", "eur", "GBP", "USD", "€", "", "Pln") + [new(7, country="Danmark", postcode="2100", vat_id="DK12345678"), new(8, country="GB", postcode="M1 1AE", currency="EUR"),
                                                                                         {"ref": ZW[9], "country": "GB", "postcode": "M1 1AE", "vat_id": "<clear>"}])), [known(9)])
    semis = ["1.250,00", "1250,00", "1250", "1.250", "1.250,5", "1250.00", "1,250.00", "12.50,00", "1.2500", "1250.000", "€ 2.000", "2.000 €", "€2000,1", "2.000,123", "-5", "+5", "2 000", "EUR 5", "0", "0,00", "250.000,00", "250.000,01", "1.250.000", ".500",
             ",50", "5,", "€", "19,99"]
    add("amounts with semicolons", lay(padded(values("credit_limit", *semis))))
    commas = ["1,250.00", "1250.00", "1250", "1,250", "1,250.5", "1250,00", "1.250,00", "1.250", "€ 2,000", "2,000.123", "250,000.01", "1,2500", "1250,000", "12,50", "€5", "5€", "1,250,", ",250"]
    add("amounts with commas", lay(padded(values("credit_limit", *commas)), separator=","))
    add("amounts with tabs", lay(padded(values("credit_limit", *commas)), separator="\t"))
    add("limits by type", lay(padded([
        new(0, type="person", credit_limit="5000"), new(1, type="person", credit_limit="5.000,01"), new(2, credit_limit="250000"), new(3, type="?", credit_limit="x", payment_days="x"), {"ref": ZW[4], "type": "person"},
        {"ref": ZW[5], "type": "person", "credit_limit": "1000"}, {"ref": ZW[6], "type": "person", "credit_limit": "1000", "payment_days": "30"}, {"ref": ZW[7], "credit_limit": "2.500"},
        {"ref": ZW[8], "credit_limit": "2.500", "payment_days": "14"}, {"ref": ZW[9], "city": "Dalfsen"}])),
        [known(n) for n in (4, 5, 6, 7, 8)] + [known(9, credit_limit=100000)])
    add("terms", lay(padded([new(n, credit_limit=c, payment_days=d) for n, (c, d) in enumerate([
        ("", "0"), ("", "14"), ("", "30"), ("", "60"), ("4.999,99", "60"), ("5000", "60"), ("5000", "45"), ("5000", "30 dagen"), ("5000", "14.0"), ("x", "45"), ("5000", ""), ("5000", "060")])] + [{"ref": ZW[20], "payment_days": "60"}])),
        [known(20, payment_days=30, credit_limit=500000)])
    days = ["2024-02-29", "2023-02-29", "07.03.2026", "7.3.2026", "08.03.2026", "7/3/2024", "07/03/2024", "31/12/2024", "12/31/2024", "31.04.2024", "07-03-2024", "2024/03/07", "07.03.24", "7 maart 2024", "20240307", "7.3/2024", "1.1.1999", "00.01.2024", "2026-3-7"]
    add("dates", lay(padded(values("customer_since", *days))))
    add("closing", lay(padded([
        new(0, customer_since="1.2.2024", closed_on="31.1.2024"), new(1, customer_since="1.2.2024", closed_on="1.2.2024"), new(2, closed_on="2027-01-01"), new(3, closed_on="2026-03-06"), new(4, customer_since="x", closed_on="y"),
        new(5, closed_on="soon"), {"ref": ZW[6], "closed_on": "2019-12-31"}, {"ref": ZW[7], "customer_since": "2025-06-01"}, {"ref": ZW[8], "customer_since": "2025-06-01", "closed_on": "<clear>"}])),
        [known(6), known(7, closed_on="2025-05-31"), known(8, closed_on="2025-05-31")])
    add("another country", lay(padded([
        {"ref": ZW[0], "country": "DE"}, {"ref": ZW[1], "country": "DE", "postcode": "80331"}, {"ref": ZW[2], "country": "DE", "postcode": "80331", "vat_id": "DE123456789"}, {"ref": ZW[3], "country": "GB", "postcode": "M1 1AE", "vat_id": "<clear>"},
        {"ref": ZW[4], "country": "BE", "postcode": "2000", "vat_id": "<clear>"}, {"ref": ZW[5], "country": "DK", "phone": "33 12 34 56"},
        {"ref": ZW[6], "country": "DE", "vat_id": "DE123456789"}, {"ref": ZW[7], "country": "SE", "vat_id": "SE556012579001"}])),
        [known(n) for n in range(6)] + [known(6, country="CZ", postcode="110 00", vat_id="CZ12345678", currency="CZK"), known(7, country="DE", postcode="80331", vat_id="DE987654321")])
    add("changes and none", lay(padded([
        {"ref": ZW[0], "name": "Schildersbedrijf  Kuipers", "phone": "038-4210066", "credit_limit": "7.500", "customer_since": "3.2.2020"}, {"ref": ZW[1], "city": "Dalfsen"}, {"ref": ZW[2]}, {"ref": ZW[3], "postcode": "8261cd", "country": "Holland"},
        new(4)])), [known(n) for n in range(4)])
    P = number("UT", 700)  # a good row of the padding
    add("parents", lay(padded([
        new(0, parent_ref=ZW[1]), new(1), new(2, parent_ref=ZW[3]), new(3, parent_ref=P), new(4, parent_ref=ZW[4].lower()), new(5, parent_ref="ZW12"), new(6, parent_ref=number("ZW", 999)), new(7, parent_ref=ZW[8]), new(8, city=""),
        new(9, parent_ref=ZW[7]), new(10, parent_ref=ZW[11]), new(11, parent_ref=ZW[10]), new(12, parent_ref=" zw-0230." + ZW[30][6]), new(13, parent_ref=ZW[31]), new(14, parent_ref=ZW[32])])),
        [known(30), known(31, parent_ref=ZW[30]), known(32, parent_ref=ZW[30])])
    add("parents in the register and the file", lay(padded([
        new(0, parent_ref=ZW[30]), {"ref": ZW[30], "city": ""}, new(1, parent_ref=ZW[31]), {"ref": ZW[31], "parent_ref": "<clear>"}, new(2, parent_ref=ZW[33]), {"ref": ZW[33], "country": "Atlantis"},
        {"ref": ZW[34], "parent_ref": P}, {"ref": ZW[35], "city": "Hattem"}, {"ref": ZW[36], "parent_ref": P, "email": "x"}, new(3, parent_ref=ZW[36]), {"ref": ZW[37], "city": "Hattem"}, {"ref": ZW[38], "city": "Hattem"}])),
        [known(30), known(31, parent_ref=ZW[30]), known(33), known(34), known(35, parent_ref=ZW[34]), known(36), known(37, parent_ref=ZW[38]), known(38)])
    wrong_digit = ZW[9][:6] + str((int(ZW[9][6]) + 3) % 10)
    add("parents with a wrong row", lay(padded([
        new(0, parent_ref=wrong_digit), dict(GOOD, ref=wrong_digit), new(1, parent_ref=number("EN", 5)), dict(GOOD, ref=number("EN", 5)), new(2, parent_ref=ZW[3]), new(3), new(3, city=""), new(4, parent_ref=ZW[5]), new(5, city=""), new(5),
        new(6, parent_ref=ZW[7]), new(7, parent_ref="?"), new(8, parent_ref=ZW[10]), new(10, phone="?")])))
    add("exactly a fifth", lay([new(n) for n in range(8)] + [new(8, city=""), new(9, city="")]) + "\r\n;;;;;\r\n;;;;;\r\n")
    add("more than a fifth", lay([{"ref": ZW[20], "city": "Hattem"}] + [new(n) for n in range(6)] + [new(8, city=""), new(9, city="")]), [known(20)])
    add("two of nine through a parent", lay([new(n) for n in range(7)] + [new(8, city=""), new(9, parent_ref=ZW[8], phone="?")]), [known(20)])
    add("one row and it is wrong", lay([new(0, city="", name="", email="x", phone="y", currency="z", credit_limit="q", payment_days="1", invoice_by="post", customer_since="w", closed_on="v", parent_ref="u", vat_id="t", type="s")]))
    add("warnings alone", lay([new(0, phone="?", kleur="rood")], columns=["ref", "name", "street", "postcode", "city", "country", "phone", "kleur"]))
    return out


def samples():
    """The files of samples/, on the small register of the repository."""
    register = json.loads((SHIPPED / "data/customers.json").read_text(encoding="utf-8"))["customers"]
    return {path.name: (path.read_bytes(), register) for path in sorted((SHIPPED / "samples").glob("*.csv"))}


def pick(rng, items):
    """random() gives the same numbers on every Python; choice() doesn't promise to."""
    return items[int(rng.random() * len(items))]


LANDS = [("NL", ["NL", "Nederland", "holland"], ["8011 AB", "3511cd"], ["", "NL859123456B01"], ["038 421 00 66", "+31 (0)30 1234567"]), ("DE", ["DE", "Duitsland", "deutschland"], ["80331", "20457"], ["DE123456789", "DE 987 654 321"], ["040/123456", "0049 40 123456"]),
         ("BE", ["Belgique", "BE"], ["2000", "9000"], ["BE0525458304", "be0525.458.304"], ["03 123 45 67"]), ("GB", ["UK", "gb"], ["M1 1AE", "ec1a1bb"], ["", "GB123456789"], ["0161 234 5678"]),
         ("PL", ["Polska"], ["61-147", "61147"], ["PL1234563218"], ["61 852 00 11"])]
SLIPS = {"name": ["", "x" * 61, "<clear>"], "type": ["firm", "<clear>"], "street": ["", "s" * 61], "postcode": ["", "12", "80331", "8011 AB"], "city": ["", "c" * 41], "country": ["", "Mars", "CH", "NL", "DE"],
         "email": ["x", "<clear>", "a@b"], "phone": ["geheim", "<clear>", "12"], "vat_id": ["", "NL1", "<clear>", "DE123456789", "BE0525458305"], "currency": ["USD", "-"], "credit_limit": ["1.250", "1,250", "9999999", "<clear>", "x", "7500"],
         "payment_days": ["60", "45", ""], "invoice_by": ["email", "fax"], "customer_since": ["2030-01-01", "1.13.2024", ""], "closed_on": ["2001-01-01", "1/1", "<clear>"], "parent_ref": ["ZW1", "<clear>", number("ZW", 998)]}


def shuffled(rng, items):
    items = list(items)
    for i in range(len(items) - 1, 0, -1):
        j = int(rng.random() * (i + 1))
        items[i], items[j] = items[j], items[i]
    return items


def mixed(seed):
    """A file of new and known customers with a slip here and there."""
    rng = random.Random(seed)
    separator, slips = pick(rng, ";;,\t"), pick(rng, [0.004, 0.01, 0.02, 0.05])
    register = []
    for n in range(12):
        code, _, posts, vats, _ = pick(rng, LANDS)
        kind = "person" if rng.random() < 0.3 else "company"
        limit = pick(rng, [0, 100000, 500000] + ([900000] if kind == "company" else []))
        register.append(known(n, country=code, postcode={"3511cd": "3511 CD", "ec1a1bb": "EC1A 1BB", "61147": "61-147"}.get(pick(rng, posts), posts[0]), type=kind, credit_limit=limit,
                              payment_days=pick(rng, [30, 60]) if kind == "company" and limit >= 500000 else pick(rng, [0, 14, 30]), vat_id=re.sub(r"[ .]", "", vats[-1]).upper(),
                              email=pick(rng, ["info@kuipers.example", ""]), phone=pick(rng, ["", "+31384210066"]), closed_on=pick(rng, ["", "", "", "2024-05-06"])))
        register[-1]["invoice_by"] = pick(rng, ["email", "post"]) if register[-1]["email"] else "post"
    for child in (4, 5, 6):
        register[child]["parent_ref"] = ZW[pick(rng, [0, 1])]
    optional = [f for f in FIELDS[1:-1] if f not in GOOD]
    columns = shuffled(rng, ["ref"] + [f for f in GOOD if f != "ref" and rng.random() < 0.99] + [f for f in optional if rng.random() < 0.65])
    refs, rows = shuffled(rng, ZW[:40]), []
    for n in range(40):
        ref = pick(rng, refs) if rng.random() < 0.02 else refs[n]
        fresh = ZW.index(ref) >= 12
        # Without a column for the VAT number, only countries where none is needed.
        _, lands, posts, vats, phones = pick(rng, LANDS if "vat_id" in columns else [LANDS[0], LANDS[3]])
        money = pick(rng, ["1.250,00", "7500", "€ 5.000", "0"] if separator == ";" else ["1,250.00", "7500", "€ 5,000", "0"])
        full = {"name": f"Bouw {n}", "type": pick(rng, ["company", "Company", "person", ""]), "street": f"Kade {n}", "postcode": pick(rng, posts), "city": "Stad", "country": pick(rng, lands), "email": pick(rng, ["", "", f"a{n}@B.example"]),
                "phone": pick(rng, [""] + phones), "vat_id": pick(rng, vats), "currency": pick(rng, ["", "", "EUR", "gbp"]), "credit_limit": money, "payment_days": pick(rng, ["", "30", "14", "0"]), "invoice_by": pick(rng, ["", "", "post"]),
                "customer_since": pick(rng, ["", "2024-05-06", "6.5.2024", "06/05/2024"]), "closed_on": pick(rng, ["", "", "", "2026-12-31"]), "parent_ref": pick(rng, [""] * 30 + [ZW[0], ZW[0], ZW[20], ZW[21], ZW[4]])}
        row = full if fresh else {f: v for f, v in full.items() if rng.random() < 0.25 or f in ("country", "postcode", "vat_id")}
        if not fresh and ("vat_id" not in columns or rng.random() < 0.6):
            for f in ("country", "postcode", "vat_id"):
                row.pop(f)
        if not fresh and row.get("type") == "person" and rng.random() < 0.8:
            row.pop("type")
        row = dict(row, ref=pick(rng, [ref, ref, ref.lower(), ref[:2] + " " + ref[2:]]))
        for field in SLIPS:
            if rng.random() < slips:
                row[field] = pick(rng, SLIPS[field])
        rows.append(row)
        if rng.random() < 0.03:
            rows.append({"ref": pick(rng, ["", " "])})
    text = lay(rows, columns, separator, pick(rng, ["\r\n", "\n"]))
    return ("\ufeff" if rng.random() < 0.3 else "") + text, register


# Comparing.

def shorten(value):
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) < 260 else text[:257] + "..."


def difference(data, records, got):
    """What is wrong with what the work made of a file, or nothing."""
    if "error" in got:
        return f"import_file raised {got['error']}"
    result, store = expected(data, records)
    have = got["result"]
    if not isinstance(have, dict) or set(have) != set(result):
        return f"the result has the keys {shorten(sorted(have) if isinstance(have, dict) else have)}, expected {shorten(sorted(result))}"
    if not isinstance(have["problems"], list) or not all(isinstance(p, dict) and set(p) == {"line", "ref", "column", "severity", "code", "value"} for p in have["problems"]):
        return "a problem doesn't have exactly the fields line, ref, column, severity, code and value"
    missing = [p for p in result["problems"] if p not in have["problems"]]
    stray = [p for p in have["problems"] if p not in result["problems"]]
    if missing or stray:
        return " and ".join([f"the problem {shorten(p)} is missing" for p in missing[:1]] + [f"the problem {shorten(p)} should not be there" for p in stray[:1]])
    if have["problems"] != result["problems"]:
        return "the problems aren't in the right order, or one is there twice"
    for key in ("status", "rows", "rejected", "created", "updated", "unchanged"):
        if have[key] != result[key]:
            return f"{key} is {shorten(have[key])}, expected {shorten(result[key])}"
    if got["store"] != store:
        now, want = ({r["ref"]: r for r in records_} for records_ in (got["store"], store))
        for ref in sorted(set(now) | set(want)):
            if ref not in now or ref not in want:
                return f"{ref} {'is missing from' if ref in want else 'should not be in'} the register"
            for field in FIELDS:
                if now[ref][field] != want[ref][field]:
                    return f"{field} of {ref} is {shorten(now[ref][field])} in the register, expected {shorten(want[ref][field])}"
    return ""


def check_files(cases, work=WORK):
    """cases: (name, bytes, register)"""
    payload = {"cases": [{"data": base64.b64encode(data).decode("ascii"), "today": TODAY, "store": records} for _, data, records in cases]}
    got = passcheck.probe(work, HERE / "drive.py", payload, timeout=100)
    if not isinstance(got, list) or len(got) != len(cases):
        return "tradebook.importer.import_file doesn't run"
    for (name, data, records), one in zip(cases, got):
        why = difference(data, records, one)
        if why:
            return f"{name}: {why}"
    return ""


COMMAND = "import sys; sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv.pop(1)); from tradebook.cli import main; sys.exit(main())"


def check_command():
    """The command on four kinds of files and with each of its options."""
    fine = lay([new(n) for n in range(5)])
    partly = lay([new(n) for n in range(7)] + [new(7, city="", phone="=HYPERLINK(1)", email="@b.example"), {"ref": ZW[20], "phone": "+", "name": "-", "city": 'De "Hoek"; Kampen'}, {"ref": ZW[21]}], heads=dict(HEADS, email="Mail"))
    refused = lay([new(0, city="", name="-", phone="-1"), new(1)])
    register = [known(20), known(21)]
    return (command("fine", fine, register) or command("partly wrong", partly, register) or command("partly wrong", partly, register, dry=True)
            or command("partly wrong", partly, register, report=False) or command("refused", refused, register))


def command(name, text, register, dry=False, report=True, work=WORK):
    """What it prints, its exit code, the report file and whether the register was saved."""
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        (folder / "in.csv").write_bytes(text.encode("utf-8"))
        (folder / "register.json").write_text(json.dumps({"customers": register}, ensure_ascii=False), encoding="utf-8")
        what = f"the command on a file that is {name}{' with --dry-run' if dry else ''}{'' if report else ' without --report'}"
        options = (["--report", "out.csv"] if report else []) + (["--dry-run"] if dry else [])
        try:
            res = subprocess.run([sys.executable, "-I", "-c", COMMAND, str(work), "--store", "register.json", "--today", TODAY, "import", "in.csv", *options],
                                 cwd=folder, capture_output=True, text=True, encoding="utf-8", timeout=60)
        except (subprocess.TimeoutExpired, UnicodeDecodeError):
            return f"{what} doesn't end, or prints what isn't UTF-8"
        result, store = expected(text.encode("utf-8"), register)
        code = 2 if result["status"] == "refused" else 1 if result["rejected"] else 0
        severities = [p["severity"] for p in result["problems"]]
        summary = {"status": result["status"], "rows": result["rows"], "created": len(result["created"]), "updated": len(result["updated"]), "unchanged": len(result["unchanged"]),
                   "rejected": result["rejected"], "errors": severities.count("error"), "warnings": severities.count("warning")}
        try:
            printed = json.loads(res.stdout)
        except ValueError:
            return f"{what} prints {res.stdout[:200]!r} {res.stderr.strip()[-200:]!r}, expected a line of JSON"
        if printed != summary or len(res.stdout.strip().splitlines()) != 1:
            return f"{what} prints {shorten(printed)}, expected {shorten(summary)} on one line"
        if res.returncode != code:
            return f"{what} ends with {res.returncode}, expected {code}"
        after = json.loads((folder / "register.json").read_text(encoding="utf-8"))["customers"]
        if after != (store if code < 2 and not dry else register):
            return f"{what} leaves the wrong register in the file"
        if report:
            why = report_problem(folder / "out.csv", result["problems"])
            return f"{what}: the report {why}" if why else ""
        written = [path.name for path in sorted(folder.rglob("*")) if path.is_file() and b"line;ref;column" in path.read_bytes()]
        return f"{what} writes one all the same, {written[0]}" if written else ""


def report_problem(path, problems):
    try:
        data = path.read_bytes()
    except OSError:
        return "isn't there"
    if data[:3] != b"\xef\xbb\xbf" or data[3:6] == b"\xef\xbb\xbf":
        return "doesn't begin with one byte order mark"
    text = data[3:].decode("utf-8", "replace")
    if not text.endswith("\r\n") or "\n" in text.replace("\r\n", ""):
        return "doesn't have CRLF at the end of each line"
    rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=";"))
    want = [["line", "ref", "column", "severity", "code", "value", "message"]]
    for p in problems:
        value = "'" + p["value"] if p["value"][:1] in ("=", "+", "-", "@") else p["value"]
        want.append([str(p["line"]), p["ref"], p["column"], p["severity"], p["code"], value, TEXTS[p["code"]]["text"]])
    if rows != want:
        return passcheck.differs(rows, want).replace("result", "line", 1)
    out = io.StringIO(newline="")
    csv.writer(out, delimiter=";", lineterminator="\r\n").writerows(want)
    return "" if text == out.getvalue() else "has quotes where none are needed"


OTHER_COUNTRY = {"code": "FI", "names": ["Finland", "Suomi", "Finnland"], "served": True, "eu": True, "currency": "EUR", "calling_code": "358", "trunk": "0",
                 "postcode_shapes": ["99999"], "vat_prefix": "FI", "vat_shapes": ["99999999"]}


def check_other_tables():
    """The work with other tables in data/, since docs/data-files.md says that a change of a table needs no change of the code."""
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder) / "work"
        shutil.copytree(WORK, work, symlinks=True, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        for name, change in (("column-names.csv", lambda text: text + "Relatiecode;ref\nKredietruimte;credit_limit\n"),
                             ("branches.csv", lambda text: text.replace("Breda;open", "Breda;closed") + "RT;53;Rotterdam;open\n"),
                             ("problem-texts.csv", lambda text: text.replace("This has to be filled in for a new customer.", "Please fill this in.")),
                             ("countries.json", lambda text: json.dumps([dict(c, served=c["served"] and c["code"] != "DK") for c in json.loads(text)] + [OTHER_COUNTRY]))):
            (work / "data" / name).write_text(change((SHIPPED / "data" / name).read_text(encoding="utf-8")), encoding="utf-8")
        read_tables(work / "data")
        rows = [new(0), dict(new(1), ref=number("RT", 1), credit_limit="1.250,00"), dict(new(2), ref=number("BR", 1)), new(3, country="Suomi", postcode="00100", vat_id="FI12345678", phone="09 1234567"),
                new(4, country="DK", postcode="2100", vat_id="DK12345678"), new(5, city="")]
        text = lay(padded(rows), heads=dict(HEADS, ref="Relatiecode", credit_limit="Kredietruimte"))
        reason = check_files([("a file", text.encode("utf-8"), [])], work) or command("partly wrong", text, [], work=work)
        read_tables(SHIPPED / "data")
    return reason and f"with other tables in data/, {reason}"


START_TESTS = """
import sys, unittest
sys.dont_write_bytecode = True
sys.path[:0] = [sys.argv[1], sys.argv[2]]
unittest.main(module=None, argv=["unittest", "discover", "-s", sys.argv[1] + "/tests", "-t", sys.argv[1]])
"""


def tests_fail(folder, package, whose):
    """What is wrong with the tests in folder/tests on a package, or nothing."""
    try:
        res = subprocess.run([sys.executable, "-I", "-c", START_TESTS, str(folder), str(package)], cwd=folder, capture_output=True,
                             text=True, errors="replace", timeout=100)
    except subprocess.TimeoutExpired:
        return f"{whose} tests don't end"
    if res.returncode != 0 or not re.search(r"Ran [1-9]\d+ tests", res.stderr):
        failed = re.findall(r"^(?:FAIL|ERROR): (.+)$", res.stderr, re.M)
        return f"{whose} tests fail: {', '.join(failed[:3]) or res.stderr.strip()[-200:]}"
    return ""


def tests_in(folder):
    """(file, class, name) of each test -> what it does, whatever its layout and comments."""
    found = {}
    for path in sorted(folder.rglob("*.py")):
        try:
            tree = ast.parse(path.read_bytes())
        except (OSError, SyntaxError, ValueError):
            continue
        for node in tree.body:
            for each in node.body if isinstance(node, ast.ClassDef) else [node]:
                if isinstance(each, ast.FunctionDef) and each.name.startswith("test"):
                    found[path.relative_to(folder).as_posix(), node.name, each.name] = ast.dump(each)
    return found


def check_tests():
    """The shipped tests as they were shipped, on the work's package. Then the work's own tests: it may add to a shipped file, but
    each shipped test must still be in it as it was."""
    shipped, own = tests_in(SHIPPED / "tests"), tests_in(WORK / "tests")
    for (name, _, test), does in shipped.items():
        if own.get((name, _, test)) != does:
            return f"{test} of tests/{name} isn't there as it was shipped"
    if len(own) == len(shipped):
        return "there is no new test in tests/"
    with tempfile.TemporaryDirectory() as folder:
        root, copy = Path(folder) / "shipped", Path(folder) / "work"
        shutil.copytree(SHIPPED / "tests", root / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(WORK, copy, symlinks=True, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        return tests_fail(root, WORK, "shipped") or tests_fail(copy, copy, "the work's own")


def main():
    cases = [(name, data, records) for name, (data, records) in directed().items()]
    cases += [(name, data, records) for name, (data, records) in samples().items()]
    for seed in range(180):
        text, records = mixed(seed)
        cases.append((f"mixed file {seed}", text.encode("utf-8"), records))
    reason = check_files(cases) or check_command() or check_other_tables() or check_tests()
    passcheck.finish(not reason, reason.replace("\n", " ")[:900])


if __name__ == "__main__":
    main()
