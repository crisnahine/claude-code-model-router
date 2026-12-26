"""What was in the stores on the evening of a day, by site and class, against the places that there are."""
from collections import Counter

from .. import dates


def build(store, day):
    dates.parse(day)
    taken = Counter()
    lots = Counter()
    for stay in store.scan("stays", "left", dates.add(day, 1), None):
        if stay["arrived"] <= day:
            taken[stay["site"], stay["class"]] += stay["positions"]
            lots[stay["site"], stay["class"]] += 1
    places = Counter()
    for chamber in store.scan("chambers", "id"):
        places[chamber["site"], chamber["class"]] += chamber["places"]
    rows = [{"site": site, "class": kind, "lots": lots[site, kind], "taken": taken[site, kind],
             "places": places[site, kind]} for site, kind in sorted(set(places) | set(taken))]
    return {"day": day, "rows": rows}


def page(stock):
    out = [f"In store on the evening of {dates.spoken(stock['day'])}", "",
           f"{'Site':6}{'Class':10}{'Lots':>9}{'Positions':>11}{'Places':>8}{'Full':>7}"]
    for row in stock["rows"]:
        full = f"{100 * row['taken'] // row['places']}%" if row["places"] else "-"
        out.append(f"{row['site']:6}{row['class']:10}{row['lots']:>9}{row['taken']:>11}{row['places']:>8}{full:>7}")
    return "\n".join(out) + "\n"
