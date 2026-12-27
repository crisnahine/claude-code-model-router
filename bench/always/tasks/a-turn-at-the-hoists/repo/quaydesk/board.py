"""The screen on the quay. docs/board.md shows it."""
WORDS = {"free": "free", "inspection": "inspection", "out": "out of order"}


def lines(status):
    width = max(len(hoist["name"]) for hoist in status["hoists"])
    shown = [f"{hoist['name']:{width}}  {hoist['vessel'] or WORDS[hoist['state']]}" for hoist in status["hoists"]]
    line = status["line"]
    more = f" and {len(line) - 2} more" if len(line) > 2 else ""
    return shown + ["", f"Next: {', '.join(line[:2])}{more}" if line else "Nobody waits"]
