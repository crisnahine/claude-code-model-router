# Branches and customer numbers

A customer number is two letters for the branch and five digits: `ZW01045`. The first four digits count up in the branch, and
the last one is a check digit, so that a slip of the pen gives a number that doesn't exist. Numbers are written in many ways on
paper (`zw 0104-5`, `ZW.0104.5`). In the register they are always like the first.

The check digit: multiply the four digits by 7, 3, 1 and 7, add the branch's own number from data/branches.csv, and add it all up.
The check digit is what is missing from that sum to the next multiple of ten, and 0 when the sum is one. For `ZW0104`, with 14
for Zwolle: 0·7 + 1·3 + 0·1 + 4·7 + 14 = 45, so the check digit is 5. `refs.check_digit` does it.

`python3 -m tradebook new-ref ZW` gives the next number of a branch.

## Closed branches

A branch that closed keeps its customers and their numbers: Enschede's customers are served from Zwolle, and still have
their `EN` numbers. A closed branch gets no new customers.
