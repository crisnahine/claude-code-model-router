# The files in marks/

Each file is named after the examiner and numbered, so `E04-2.csv` is the second file of E04. An examiner's later file has
what was entered since the one before. Corrections are new lines too, so one script can be in several files of the same
examiner. Lines are in the order in which the office scanned the sheets, and not always in the order of the entries.

| Column | Meaning |
| :-- | :-- |
| `script` | The number of the script |
| `entered` | When the examiner entered the points, day and time |
| `content`, `structure`, `range`, `accuracy` | The points. A `-` means that the examiner hasn't given any yet |

Our two offices have set up their spreadsheets differently. Files from Merrowby have commas between the columns and points
in the numbers (`7.5`). Files from Tarvin have semicolons between the columns and commas in the numbers (`7,5`).
