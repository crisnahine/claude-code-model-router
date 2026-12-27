# Double marking

Each script is marked by two examiners who don't know of each other. An examiner gives 0 to 10 points, in steps of half a
point, for each of four criteria: content, structure, range and accuracy. The *total* of a marking is their sum, 40 at
most.

## Which markings count

If an examiner has entered a script more than once, only the last entry is a marking, and the ones before it are void. That
is so even if the last one isn't complete.

A marking counts when both of these hold:

- It is complete, which means that all four criteria have points. Zero points are points.
- The examiner was accredited for the level of the script on the day of the entry. `examiners.csv` has the first and the last
  day of each accreditation, and both belong to it. Without a last day it still goes on. An examiner whose accreditation
  was interrupted has a line for each time.

## When a third examiner is needed

A valid script on which two markings count goes to a third examiner if at least one of these is true:

1. The two totals differ by more than 5 points.
2. The two differ by 3 points or more in at least one criterion.
3. One total reaches the pass mark of the level and the other one doesn't.

| Level | Pass mark |
| :-- | --: |
| A2 | 20 |
| B1 | 22 |
| B2 | 24 |
| C1 | 26 |

A script on which three markings count has had its third examiner already. A script with only one marking or none that
counts waits for its second examiner first. Neither of them is on the list. Nor is a void script, whatever its marks are.

## The list

The list for the third examiners is a file `THIRD.csv` with the columns `script`, `lower` and `higher`: the number of the
script, and the two totals, the lower one first.
