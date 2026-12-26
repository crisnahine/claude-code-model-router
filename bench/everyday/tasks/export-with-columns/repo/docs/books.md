# The three books

They are CSV files in UTF-8 with commas, in `data/`. You may change them in a spreadsheet when the program doesn't run,
but save them as CSV with the same columns in the same order, and don't let the spreadsheet turn the dates round.

## items.csv

| Column | What it holds |
| :-- | :-- |
| `id` | the number on the label, `T` and three digits. A number is never given out again. |
| `name` | what we call it |
| `category` | `cleaning`, `decorating`, `drills`, `events`, `garden`, `kitchen`, `ladders`, `measuring` or `saws` |
| `shelf` | the letter of the rack and the number of the shelf |
| `condition` | `new`, `good`, `worn` or `broken`. A broken item stays in the book but can't be lent. |
| `value` | what a new one costs, in pounds |
| `deposit` | what we take when it goes out, in pounds. It is also the most that a late loan can cost. |
| `bought` | the day on which we got it |
| `donor` | who gave it to us, empty when we bought it |
| `note` | what the desk has to know |

## members.csv

| Column | What it holds |
| :-- | :-- |
| `id` | the number on the card, `M` and three digits |
| `name` | the person or the group |
| `kind` | `standard`, `concession` or `group` |
| `joined` | the day on which they joined |
| `email`, `phone`, `street` | how we reach them. The first may be empty. |

## loans.csv

| Column | What it holds |
| :-- | :-- |
| `id` | `L` and four digits, in the order in which loans were made |
| `item`, `member` | the numbers from the other two books |
| `lent` | the day on which it went out |
| `due` | the day on which it has to be back |
| `back` | the day on which it came back, empty as long as it is out |

## What an export has beside these

`export` works some columns out:

| Table | Column | What it holds |
| :-- | :-- | :-- |
| items | `out` | whether it is lent now |
| items | `times_lent` | how many loans it had, the open one included |
| members | `loans_open` | how many things they have now |
| members | `times_lent` | how many loans they ever had |
| members | `fees` | all their fees, for loans that are still out too |
| loans | `item_name`, `member_name` | the names that belong to the numbers |
| loans | `days_late` | the days after `due`, up to `back` or to today |
| loans | `fee` | what the loan costs by [the rules](fees.md) |
