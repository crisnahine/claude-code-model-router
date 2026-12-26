# Fees

`data/fees.json` has the full fee of each kind of member for each year.

- Who is 17 or younger on 1 January of the year pays half.
- Who joins on 1 July or later pays half for that first year.
- Who does both pays a quarter.
- Who leaves during a year pays for the whole of it. Who left before 1 January pays nothing, and neither does somebody who
  joins after the year.
- A part of a cent is rounded up.

`fees YEAR` prints a line for each member who pays something, with the number, the name and the amount, and then the sum.
