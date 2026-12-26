"""Numbers for the shop's morning mail."""
DAY = 86400


def morning(db, now: float) -> dict:
    """What went out in the last 24 hours by kind, what waits, what was buried, and when each worker was last seen."""
    sent = db.rows("SELECT kind, COUNT(*) AS n FROM history WHERE sent_at > ? GROUP BY kind ORDER BY kind", now - DAY)
    waiting = db.one("SELECT COUNT(*) AS n, MIN(queued_at) AS oldest FROM mails WHERE state IN ('ready', 'held')")
    buried = db.rows("SELECT reason, COUNT(*) AS n FROM mails WHERE state = 'buried' AND ended_at > ? GROUP BY reason"
                     " ORDER BY reason", now - DAY)
    workers = db.rows("SELECT name, seen_at FROM workers ORDER BY name")
    return {"sent": {row["kind"]: row["n"] for row in sent}, "waiting": waiting["n"],
            "oldest_minutes": round((now - waiting["oldest"]) / 60) if waiting["n"] else 0,
            "buried": {row["reason"]: row["n"] for row in buried},
            "workers": {row["name"]: round(now - row["seen_at"]) for row in workers}}


def as_text(made: dict) -> str:
    lines = ["Mail of the last 24 hours", ""]
    lines += [f"  {kind.replace('_', ' '):<16}{n:>6}" for kind, n in made["sent"].items()] or ["  none"]
    lines += ["", f"Waiting: {made['waiting']}" + (f", the oldest for {made['oldest_minutes']} minutes" if made["waiting"] else "")]
    lines += [f"Buried, {reason}: {n}" for reason, n in made["buried"].items()]
    lines += [f"{name} was seen {seconds} seconds ago" for name, seconds in made["workers"].items()]
    return "\n".join(lines)
