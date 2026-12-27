"""A small school for the tests, written to a folder of its own."""
import json
import tempfile
from pathlib import Path

from termbook.store import School

HEADS = {"closures": "first,last,building,announced,reason", "changes": "course,lesson,change,day,start,teacher",
         "participants": "id,name,course,from_lesson"}
CLOSURES = ("2026-05-14,2026-05-17,all,2025-11-03,Spring holidays", "2026-05-27,2026-05-27,mill,2026-05-26,No power",
            "2026-06-10,2026-06-11,quay,2026-05-20,New windows")
PEOPLE = ("P1,Ada Fennimore,EN-A1-01,", "P2,Bram Oostveld,EN-A1-01,4", "P3,Cleo Marchetti,EN-A1-01,")


def school(case, closures=CLOSURES, changes=(), register=(), lessons=12):
    """A course on Mondays and Wednesdays from 4 May 2026, planned on 1 April."""
    folder = tempfile.TemporaryDirectory()
    case.addCleanup(folder.cleanup)
    root = Path(folder.name)
    course = {"id": "EN-A1-01", "title": "English A1", "building": "mill", "room": "5", "teacher": "K. Nordahl",
              "planned_on": "2026-04-01", "first_day": "2026-05-04", "lessons": lessons,
              "slots": [{"weekday": "Mon", "start": "18:00", "minutes": 90}, {"weekday": "Wed", "start": "10:00", "minutes": 60}]}
    (root / "school.json").write_text(json.dumps({"name": "Test School", "town": "Testing", "courses": [course],
                                                  "buildings": {"mill": "Mill Street", "quay": "Quay House"}}), encoding="utf-8")
    for name, rows in (("closures", closures), ("changes", changes), ("participants", PEOPLE)):
        (root / f"{name}.csv").write_text("\n".join([HEADS[name], *rows]) + "\n", encoding="utf-8")
    if register:
        (root / "register").mkdir()
        (root / "register" / "EN-A1-01.csv").write_text("\n".join(["lesson,participant,entry", *register]) + "\n", encoding="utf-8")
    return School(root)
