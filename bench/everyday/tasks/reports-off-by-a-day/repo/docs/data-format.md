# The data folder

```
data/
  branches.json
  vat.json
  web/<date>.csv
  tills/<branch>/<date>.log
```

All files are UTF-8. Amounts are in hundredths of the branch's currency, also where it has no coin that small. A date
for which there is no file had no orders.

## branches.json

A list with one object per branch:

| Field | Meaning |
| :-- | :-- |
| `id` | The branch's short name, used in commands, in web orders and as a folder name. |
| `name` | The name on reports. |
| `country` | Two letters. Picks the VAT rate. |
| `currency` | Three letters. |
| `zone` | The time zone of the branch, by its IANA name. |
| `till_zone` | Only where the clocks of the tills are not on the branch's time: the zone that they are set to. |
| `opened` | The date of the first trading day. |
| `day_starts` | A list of `{"from": date, "at": "HH:MM"}`, oldest first. See [trading-day.md](trading-day.md). The first `from` is the opening date. |

The tills of our Kathmandu branch were set up in Kolkata and run on Indian time. That is why `till_zone` exists.

## Web orders: web/\<date\>.csv

The web shop runs on UTC and starts a new file at midnight UTC. A file has the orders of all branches, in the order in
which they came in:

```
order,branch,placed_at,kind,total
W-58KQ2,leipzig,2026-10-24T17:20:41Z,sale,2380
W-58KR9,porto,2026-10-24T17:21:03Z,refund,1150
```

`kind` is `sale` or `refund`. `total` is never negative, and a refund's total is what was given back.

## Till logs: tills/\<branch\>/\<date\>.log

The tills of a branch write into one log. A line has the time, the order, the kind and the total, with spaces between
them:

```
12:41:07 T2-004187 sale 1490
12:43:55 T1-007702 refund 620
```

- The date of the file and the times in it are those that the till's own clock showed. There is no offset in the log.
- The tills change to summer time and back by themselves, at the legal moment of the zone that they are set to. So a
  till never writes a time that its clock skipped.
- When the clock is put back, it shows some times twice. In the second run the till writes a `b` after them: `02:14:09b`
  is later than `02:51:30`.
- Lines are in the order in which the server got them, which is not always the order of the times.

An order's number is unique within its branch.

## vat.json

For each country a list of `{"from": date, "bps": rate}`, oldest first. See [vat.md](vat.md).
