# flies

Keeps the books of the fly floor at the Merrowdown Theatre: which bars there are, what is in stock, and what each show
hangs up. Python 3.9, nothing to install.

    python3 -m flies bars                 the bars, from the front of the stage to the back
    python3 -m flies stock fresnel        what is in stock, with its weight
    python3 -m flies show MARE            the hang list of a show
    python3 -m flies plan winter-2027     what hangs on which bar in a season
    python3 -m unittest                   the tests

`--data FOLDER` before the command takes another folder than this one, such as that of a theatre we visit.

| Path | What is in it |
| :-- | :-- |
| `flies/` | The program. `units.py` has the weights, `house.py` the bars and the stock, `shows.py` the hang lists, `planning.py` the hanging plan and `sheet.py` its print. |
| `house/bars.csv` | The bars: where they hang and what they carry. |
| `house/out-of-service.csv` | When a bar can't be used, and why. |
| `house/stock.csv`, `house/fabrics.csv` | What lamps, hardware and cloth weigh. |
| `house/grid.json` | What the grid above the stage carries in all. |
| `shows/` | A hang list for each show. |
| `seasons/` | Which show is here when. |
| `docs/data.md` | Every field of these files. |
| `docs/hanging-rules.md` | How Ansgar decides what hangs on which bar. |
| `docs/hanging-plan.md` | The plan that comes out of it, for the program and on paper. |
