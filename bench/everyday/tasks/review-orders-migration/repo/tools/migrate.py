"""Runs the migrations that a stage needs (docs/migrations.md).

    python tools/migrate.py --stage expand
"""
import argparse
import os
import re
import sys
from pathlib import Path
from typing import Any, List, NamedTuple, Set

FOLDER = Path(__file__).resolve().parent.parent / "migrations"
STAGES = ["baseline", "expand", "dual", "switch", "contract", "done"]


class Migration(NamedTuple):
    number: int
    file: str
    stage: str
    in_transaction: bool
    sql: str


def read(path: Path) -> Migration:
    text = path.read_text(encoding="utf-8")
    first, second = (text.splitlines() + ["", ""])[:2]
    stage = re.fullmatch(r"-- stage: (\w+)", first)
    if not stage or stage.group(1) not in STAGES:
        raise ValueError(f"{path.name}: the first line must name a stage")
    return Migration(int(path.name[:4]), path.name, stage.group(1), second != "-- transaction: off", text)


def pending(migrations: List[Migration], done: Set[int], stage: str) -> List[Migration]:
    """What still has to run, in order. A file of an earlier stage that was left out runs too."""
    limit = STAGES.index(stage)
    return [m for m in sorted(migrations) if m.number not in done and STAGES.index(m.stage) <= limit]


def run(connection: Any, migration: Migration) -> None:
    record = ("INSERT INTO schema_migrations (number, file) VALUES (%s, %s)", (migration.number, migration.file))
    if migration.in_transaction:
        with connection.transaction():
            connection.execute("SET LOCAL lock_timeout = '3s'")
            connection.execute(migration.sql)
            connection.execute(*record)
    else:
        connection.execute(migration.sql)
        connection.execute(*record)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the migrations up to and including a stage.")
    parser.add_argument("--stage", choices=STAGES, required=True)
    args = parser.parse_args()
    import psycopg

    migrations = [read(path) for path in FOLDER.glob("[0-9]*.sql")]
    url = os.environ.get("DATABASE_URL", "postgresql:///orders")
    with psycopg.connect(url, autocommit=True) as connection:
        exists = connection.execute("SELECT to_regclass('schema_migrations') IS NOT NULL").fetchone()[0]
        done = {row[0] for row in connection.execute("SELECT number FROM schema_migrations")} if exists else set()
        for migration in pending(migrations, done, args.stage):
            print(f"{migration.file} ...", flush=True)
            run(connection, migration)
    return 0


if __name__ == "__main__":
    sys.exit(main())
