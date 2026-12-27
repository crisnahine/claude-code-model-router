"""Stores the files that the marketplaces left: <channel>-<anything>.csv. A file that was stored moves to done/."""
import sys
from pathlib import Path

from orders import config
from orders.app import App, start
from orders.services import marketplace


def import_folder(app: App, folder: Path) -> int:
    """Gives the number of files that failed. They stay where they are, and the next run tries them again."""
    done = folder / "done"
    done.mkdir(exist_ok=True)
    failed = 0
    for path in sorted(folder.glob("*.csv")):
        channel = path.name.split("-")[0]
        try:
            with path.open(encoding="utf-8", newline="") as handle:
                orders = marketplace.read_file(channel, handle)
            new, known = marketplace.store(app, orders)
        except Exception as problem:  # one bad file must not hold up the others
            print(f"{path.name}: {type(problem).__name__}: {problem}", file=sys.stderr)
            failed += 1
            continue
        path.replace(done / path.name)
        print(f"{path.name}: {new} new, {known} known")
    return failed


def main() -> int:
    settings = config.load()
    return 1 if import_folder(start(settings), Path(settings.import_folder)) else 0


if __name__ == "__main__":
    sys.exit(main())
