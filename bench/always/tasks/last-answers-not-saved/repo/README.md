# Inkroom

The room server of Ostrel Examinations. In our writing exams the candidates write on tablets. Each room has one server,
on a small computer at the invigilator's desk. It takes every change from the tablets and brings the answer sheets to the
archive, a folder on the file server of the exam centre.

Python 3.9 or later and the standard library alone.

    python3 -m inkroom run papers/b2-writing-december.json candidates.txt /mnt/archive/room-4
    python3 -m inkroom show /mnt/archive/room-4            # who has how many answers in the archive
    python3 -m inkroom show /mnt/archive/room-4 24117      # the sheet of one candidate

| Where | What |
| :-- | :-- |
| `inkroom/server.py`, `protocol.py` | The connections of the tablets |
| `inkroom/room.py`, `paper.py` | The exam: who writes, from when until when, and which items there are |
| `inkroom/saving/` | Brings the sheets to the archive while people write |
| `inkroom/archive.py` | The archive |
| `docs/` | [architecture.md](docs/architecture.md), [saving.md](docs/saving.md), [archive.md](docs/archive.md), [protocol.md](docs/protocol.md) |
| `support/` | What the centres report |

Tests: `python3 -m unittest discover -s tests -t .` They turn the clock themselves ([tests/clock.py](tests/clock.py)), so an
exam of 75 minutes takes them no time.
