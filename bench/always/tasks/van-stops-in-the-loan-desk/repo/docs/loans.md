# Loans

1. A copy is lent on a day on which the branch is open. What it is decides for how long:

   | Kind | Days | Renewals |
   | :-- | :-- | :-- |
   | `book` | 21 | 2 |
   | `new` (novels of the last months) | 14 | none |
   | `film` | 7 | 1 |
   | `music` | 28 | 2 |

2. A loan ends so many days after it began. If the branch at which it was lent is closed on that day, the loan is due on the
   next day on which it is open.
3. A renewal can be asked for on any day, by telephone too. It gives the days of the kind again, counted from the day of the
   renewal, and rule 2 holds for the new end. If that comes out earlier than the day on which the loan is due already, that
   day stays, and the renewal counts all the same.
4. A loan isn't renewed if it had all its renewals or if somebody waits for the copy.
5. A copy can come back at any branch, on any day: they all have a letterbox for books.
6. A loan is overdue from the day after it was due.
