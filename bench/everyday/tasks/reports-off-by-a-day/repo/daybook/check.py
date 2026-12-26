"""Reads the whole data folder and lists what doesn't fit docs/data-format.md."""
from . import branches, clock, tills, vat, web
from .errors import BadData, DaybookError


def problems(data) -> list:
    known = branches.load(data)
    found = []
    for branch in known.values():
        try:
            vat.load(data, branch.country)
        except DaybookError as error:
            found.append(str(error))
    for path in sorted((data / "web").glob("*")):
        found += _web(path, known)
    for folder in sorted((data / "tills").glob("*")):
        if folder.name not in known:
            found.append(f"{folder}: no such branch")
            continue
        for path in sorted(folder.glob("*")):
            found += _till(path, known[folder.name])
    return found


def _web(path, known) -> list:
    found = []
    try:
        day = clock.parse_date(path.name[:-len(".csv")])
        for line, row in web.rows(path):
            try:
                order = web.order(path, line, row)
            except BadData as error:
                found.append(str(error))
                continue
            if row["branch"] not in known:
                found.append(f"{path}, line {line}: no such branch: {row['branch']}")
            if order.placed_at.date() != day:
                found.append(f"{path}, line {line}: an order of {order.placed_at.date()}")
    except DaybookError as error:
        found.append(str(error))
    return found


def _till(path, branch) -> list:
    try:
        numbers = [o.number for o in tills.parse(path, clock.parse_date(path.name[:-len(".log")]), branch.till_zone)]
    except DaybookError as error:
        return [str(error)]
    return [f"{path}: {n} is there twice" for n in sorted({n for n in numbers if numbers.count(n) > 1})]
