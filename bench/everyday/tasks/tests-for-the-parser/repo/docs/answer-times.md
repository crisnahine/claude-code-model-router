# Answer times

The members' meeting of April 2024 settled how soon a resident hears from us:

| Team | First answer |
| :-- | :-- |
| repairs | 2 working days |
| rents | 5 working days |
| office | 5 working days |
| urgent, any team | the same working day |

## How the days are counted

- Working days are Monday to Friday, without the days in data/holidays.json.
- The day on which the mail came in is day 0, if it is a working day and the mail came before 16:00. A later mail, or one on a
  day off, counts as if it had come on the next working day.
- An answer is on time until the end of the last day.

So a mail to repairs on Thursday at 15:59 has to be answered by the end of Monday, and one at 16:00 by the end of Tuesday.

An automatic confirmation is no answer. A note isn't one either. `pigeonhole overdue` lists the cases that are open, have never
been answered and are past their day.

The board gets the share of cases answered in time each quarter. In the third quarter of 2026 it was 91 of 100 for repairs, 97 for
rents and 88 for the office, with the boiler failure in Birch House in August as the main reason.
