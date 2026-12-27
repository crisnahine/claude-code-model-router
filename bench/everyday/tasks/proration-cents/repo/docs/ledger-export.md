# Ledger export

`python3 -m tollbook ledger FILE... --up-to N` writes the postings of the first N invoices of each account, as the
finance system imports them: a CSV file with semicolons, CRLF line ends and a header.

| Column | Meaning |
| :-- | :-- |
| `document` | Account and invoice number, such as `larkmoor-cycles-0002` |
| `date` | The first day of the invoice's period |
| `account` | The ledger account, see below |
| `cost_centre` | For revenue, if the account file has `cost_centres` |
| `amount` | With a point and two decimals. A debit is positive, a credit negative. |
| `currency` | The invoice's currency. We don't convert. |
| `text` | The item, or what else it is |

| Ledger account | For |
| :-- | :-- |
| 1200 | What the customer owes us |
| 2150 | What we owe the customer, where an invoice's total is below zero |
| 3800, 3801, 3809 | Tax: standard, reduced, exempt |
| 4000 | Revenue from plans, adjustments included |
| 4100 | Revenue from add-ons |
| 4200 | Revenue from printed matter, which is all that has the reduced rate |

Lines with the same ledger account and item are added up first. `cost_centres` then shares the sum out by weight, whole
cents only: the cents left over go to the centres with the largest remainders. The postings of a document always add up
to zero. If they don't, the export stops, since the import would refuse the whole file.

The finance system adds up the net amounts of a document for each tax account and works out the tax once more. A
document whose tax isn't the same to the cent waits there for somebody to release it by hand.
