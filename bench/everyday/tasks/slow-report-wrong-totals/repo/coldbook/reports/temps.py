"""Chambers that were out of their range, from the probe readings. docs/temperatures.md says what counts as a breach."""
from .. import dates

IN_A_ROW = 3


def build(store, day):
    dates.parse(day)
    chambers = {row["id"]: row for row in store.scan("chambers", "id")}
    by_chamber = {}
    for reading in store.scan("readings", "at", day + "T00:00", day + "T23:59"):
        by_chamber.setdefault(reading["chamber"], []).append(reading)
    breaches = []
    for code in sorted(by_chamber):
        chamber, run = chambers[code], []
        for reading in by_chamber[code]:
            if chamber["coldest"] <= reading["tenths"] <= chamber["warmest"]:
                breaches += _breach(chamber, run)
                run = []
            else:
                run.append(reading)
        breaches += _breach(chamber, run)
    return {"day": day, "chambers": len(by_chamber), "breaches": breaches}


def _breach(chamber, run):
    if len(run) < IN_A_ROW:
        return []
    middle = (chamber["coldest"] + chamber["warmest"]) / 2
    worst = max(run, key=lambda reading: abs(reading["tenths"] - middle))
    return [{"chamber": chamber["id"], "from": run[0]["at"], "to": run[-1]["at"], "worst": worst["tenths"]}]


def page(report):
    out = [f"Temperatures on {dates.spoken(report['day'])}: {report['chambers']} chambers read", ""]
    out += [f"  {b['chamber']:8} {b['from'][11:]} to {b['to'][11:]}  worst {b['worst'] / 10:.1f} °C" for b in report["breaches"]]
    return "\n".join(out if report["breaches"] else out + ["  No breach"]) + "\n"
