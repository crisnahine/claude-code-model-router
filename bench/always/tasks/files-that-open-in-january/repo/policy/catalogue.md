# How to read the catalogue and the registers

## The catalogue

A reference has three parts: the collection, the series and the number of the file. `TC/3/14` is file 14 in the series
`TC/3` of the collection `TC`. A file is catalogued as soon as it comes to us. The last new files came in 2021. Since then we
have only had documents for files that were here already.

| Column | What it holds |
|---|---|
| `reference` | The reference of the file |
| `title` | What the file is called on its cover |
| `dates` | The years of its documents when it was catalogued: `1961-1984`, or a single year, or several of these with commas. A year in square brackets isn't written on the documents but was worked out from them, and counts like any other |
| `class` | Only where the file has another class than its series |
| `extent` | How much it is |
| `box` | The box in which it was put when it was catalogued |

## Accruals

`registers/accruals.csv`: the day on which we got the documents, the file they went into, what they are, and their years.

## Persons

`registers/persons.csv`: one line for each person that a personal file is about. `born` and `died` are years, and empty if we
don't know. `proof` says how we know of the death, and is empty if nobody has proved it. `death_entered` is the day on which
the death, and its proof if there is one, went into the register.

## Stock

`registers/stock.csv`: one line whenever a file turned out to be `missing`, was `found` again, was `returned to owner` or was
`destroyed`. The last line for a file says how things stand. A file with no line is where it should be. A file that was found
went back into the box from which it was missing.

## Boxes

`registers/boxes.csv`, in the order in which things were done. A line with a file means that this one file went from `box` to
`to_box`. A line without a file means that everything that lay in `box` at that time went to `to_box`.

## Workshop and permits

`registers/workshop.csv` and `registers/permits.csv` are kept for the workshop and for the reading room. A file that the
workshop has still counts as lying in its box, and goes back into it.
