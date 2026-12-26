"""What the board and the office want to know about a month."""
from collections import Counter

from pigeonhole import routing, workdays


def month(cases, year_month, off, rules):
    """Numbers for the cases that came in during a month such as "2026-10"."""
    mine = [case for case in cases if f"{case.received:%Y-%m}" == year_month]
    timely = Counter()
    answered = Counter()
    for case in mine:
        verdict = workdays.in_time(case, off, routing.urgent(rules, case))
        if verdict is not None:
            answered[case.team] += 1
            timely[case.team] += verdict
    return {"month": year_month, "cases": len(mine), "by_team": dict(sorted(Counter(case.team for case in mine).items())),
            "by_status": dict(sorted(Counter(case.status for case in mine).items())),
            "in_time": {team: [timely[team], answered[team]] for team in sorted(answered)},
            "tags": Counter(tag for case in mine for tag in case.tags).most_common(5)}


def as_text(numbers):
    lines = [f"{numbers['month']}: {numbers['cases']} cases"]
    lines += [f"  {team:<8} {count:>4}" for team, count in numbers["by_team"].items()]
    lines += [f"  first answer in time, {team}: {good} of {total}" for team, (good, total) in numbers["in_time"].items()]
    if numbers["tags"]:
        lines.append("  most used tags: " + ", ".join(f"{tag} ({count})" for tag, count in numbers["tags"]))
    return "\n".join(lines)


def overdue(cases, today, off, rules):
    """Open cases that nobody has answered and whose day is past, the longest first, each with that day."""
    late = []
    for case in cases:
        if case.status == "open" and case.first_answer() is None:
            due = workdays.answer_by(case.received, case.team, off, routing.urgent(rules, case))
            if due < today:
                late.append((due, case))
    return sorted(late, key=lambda pair: (pair[0], pair[1].received))
