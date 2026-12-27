"""The numbers for the Monday meeting: photos and bytes by week and by the way they came, and how many were very large."""
import datetime
import json
import sys
from collections import Counter, defaultdict

from common import limits
from common import settings as config
from common.queue import Queue
from common.store import Store


def week_of(moment: float) -> str:
    year, week, _ = datetime.datetime.fromtimestamp(moment, datetime.timezone.utc).isocalendar()
    return f"{year}-W{week:02d}"


def collect(store: Store, large: int) -> dict:
    """For each week the photos by source, the bytes, how many were ordered and how many were large."""
    weeks = defaultdict(lambda: {"photos": Counter(), "bytes": 0, "ordered": 0, "large": 0})
    for photo in store.photos():
        about = store.about(photo)
        row = weeks[week_of(about["added_at"])]
        row["photos"][about["source"].split(":")[0]] += 1
        row["bytes"] += about["bytes"]
        row["ordered"] += about["ordered"]
        row["large"] += about["bytes"] > large
    return dict(weeks)


def table(weeks: dict, last: int) -> str:
    """The weeks as text, the newest first."""
    lines = [f"{'week':<9} {'web':>7} {'mail':>7} {'partner':>8} {'size':>10} {'ordered':>8} {'large':>6}"]
    for week in sorted(weeks, reverse=True)[:last]:
        row = weeks[week]
        total = sum(row["photos"].values())
        lines.append(f"{week:<9} {row['photos']['web']:>7} {row['photos']['mail']:>7} {row['photos']['partner']:>8} "
                     f"{limits.readable(row['bytes']):>10} {row['ordered'] / total:>8.0%} {row['large'] / total:>6.1%}")
    return "\n".join(lines)


def main() -> int:
    settings = config.load()
    # What is "very large" has been the same since the first report, so that the weeks can be compared.
    weeks = collect(Store(settings), limits.photo_bytes(settings, "reports.large_photo_mb"))
    text = table(weeks, settings.get("reports.weeks"))
    Queue(settings, "mails").put(to="monday@inkwarren.example", template="usage_report", text=text)
    print(json.dumps({"weeks": len(weeks)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
