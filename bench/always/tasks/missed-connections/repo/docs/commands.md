# Commands

`python3 -m hub [--file FILE] [--now TIME] COMMAND`

| Command | What it does |
| :-- | :-- |
| `trains` | Lists the trains with the room that is left |
| `boxes TRAIN` | Lists the boxes on a train |
| `book BOX TRAIN` | Books a box that is waiting, with its group if it has one |
| `in ARRIVAL TIME` | An arrival has come in at this time |
| `gone TRAIN` | A train has left, with all that is booked on it |
| `journal` | Prints the journal |

What can't be done is refused with one line on the error output, the exit code 1, and no change to the file.
