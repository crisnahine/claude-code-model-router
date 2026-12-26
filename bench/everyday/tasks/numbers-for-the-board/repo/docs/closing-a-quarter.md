# Closing a quarter

| Working day | Who | What |
| :-- | :-- | :-- |
| 1 | Billing | Writes the last invoices of the quarter. They get the last day of the quarter as their date. |
| 3 | The accountant | Sends the credit notes. |
| 3 | Finance | Takes the exports and puts them into `exports/`. |
| 4 | Finance | Works out the figures and writes `board/<quarter>.json`. |
| 5 | Head of finance | Goes through them against the bank and the quarter before, and writes the note. |
| 8 | Board | Gets the page. |

Things that went wrong before:

- **Third quarter of 2025.** A demo account with 60 seats was in the recurring revenue. It is why the definitions name
  the kinds of accounts.
- **First quarter of 2026.** The invoices of the last day were missing, since they were written on the second working day
  of April. We now take the exports after that.
- **Second quarter of 2026.** Two members of the board worked out the churn from the notes and got another result than we
  did, because we had paused customers in and they hadn't. The board then asked for a page that settles such questions.
