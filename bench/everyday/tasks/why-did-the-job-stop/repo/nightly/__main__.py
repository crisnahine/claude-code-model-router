"""The command line: python3 -m nightly JOB."""
import argparse
import sys
from pathlib import Path

from . import AREAS, bill, database, estimate, feeds, importer, meters, purge, runlog, settings


def arguments(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m nightly")
    parser.add_argument("--env", default="default", help="the file in config/ to read on top of default.ini")
    parser.add_argument("--by", help="who starts this run by hand")
    jobs = parser.add_subparsers(dest="job", required=True)
    jobs.add_parser("import", help="load the feed files of an area").add_argument("area", choices=sorted(AREAS))
    jobs.add_parser("estimate", help="give a value to meters that nobody could read")
    jobs.add_parser("bill", help="send the cycles that are due to the printer")
    jobs.add_parser("purge", help="delete old files from the archive")
    jobs.add_parser("release", help="let the import try a parked file again").add_argument("file")
    export = jobs.add_parser("meters", help="write the meters of an area to a CSV file")
    export.add_argument("area", choices=sorted(AREAS))
    export.add_argument("file", type=Path)
    return parser.parse_args(argv)


def main(argv=None):
    args = arguments(argv)
    conf = settings.load(args.env, getattr(args, "area", None))
    con = database.connect(conf.database)
    if args.job == "meters":
        meters.write_csv(args.file, meters.of_area(con, args.area).values())
        return 0
    if args.job == "release":
        return 0 if feeds.release(con, args.file) else 1
    name = f"import {args.area}" if args.job == "import" else args.job
    with runlog.Run(con, name, sys.stdout, args.env, args.by) as run:
        if args.job == "import":
            importer.run_import(con, run, args.area, conf)
        elif args.job == "estimate":
            estimate.run_estimate(con, run, conf)
        elif args.job == "bill":
            bill.run_bill(con, run, conf)
        else:
            purge.run_purge(run, conf)
    return 0 if run.status == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
