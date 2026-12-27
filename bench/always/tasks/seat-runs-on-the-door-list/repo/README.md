# Front of house at Stowbeck Hall

Prints what the volunteers need for a performance, from the export of the box office. Python 3.9, nothing to install.

    python3 -m frontdoor list data/2027-02-12.csv         the door list, on paper
    python3 -m frontdoor envelopes data/2027-02-12.csv    a label for each envelope of tickets that waits at the desk
    python3 -m frontdoor scanners data/2027-02-12.csv     the file for the two ticket scanners
    python3 -m unittest                                   the tests

| Path | What is in it |
| :-- | :-- |
| `frontdoor/export.py` | Reads the export: the performance and its parties. |
| `frontdoor/seats.py` | Seats: how they are written, and in which order they come. |
| `frontdoor/doorlist.py` | The door list. |
| `frontdoor/envelopes.py`, `frontdoor/scanners.py` | The labels, and the file for the scanners. |
| `docs/` | How the door list is used, and what the scanners can read. |
| `data/` | The exports of this season. |

A seat is a row of one or two letters and a number: `F7`, `AA12`. The wheelchair places are `W1` to `W6`. Row A is the
front row, AA is the first row of the balcony, behind Z.
