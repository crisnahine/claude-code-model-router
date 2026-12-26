# Changelog

## 2.6 (November 2026)

- `overdue` counts 27 and 28 December as days on which the office is closed. The dates are in data/holidays.json.
- A reply from a phone that puts "Von:" or "De :" above the quoted mail is cut at the right place.

## 2.5 (September 2026)

- `sort:waiting` puts the cases first that have waited longest for us.
- The month report counts a case that came back after closing once, in the month in which it first came in.

## 2.4 (June 2026)

- The search box takes several tags at once, as in `tag:heating,water`.
- A backslash in a search gets through to the end: Mr. Oduya from the accounts pastes paths of files.
- Mails of more than 200,000 characters are cut. A forwarded newsletter had filled the store.

## 2.3 (March 2026)

- Rents has a mailbox of its own, rents@. Before that, office@ passed the mails on by hand.
- The export has a column with the day of the first answer.

## 2.2 (January 2026)

- Searches are read by a parser of our own in place of `str.split`, so that `-` and quotes work.
- Cases closed for more than two years are taken out of the store by `tidy`, which asks first.

## 2.1 (October 2025)

- Cases have a team. data/routing.json says who gets what.

## 2.0 (August 2025)

- First version of the program that isn't a spreadsheet.
