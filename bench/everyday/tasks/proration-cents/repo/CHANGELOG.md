# Changelog

## 3.6.1, 2026-10-12

- `render`: the line with the days is no longer cut off when a plan's title is long.
- `cli`: an unknown command prints the list of commands.

## 3.6.0, 2026-09-07

- Accounts are billed per year too, on the same code as those per month: `periods` has one table for both.
- `revenue` spreads a yearly price over twelve months.

## 3.5.2, 2026-07-21

- `journal` and `zones`: the days of a journal are worked out together. The nightly run had spent half its time in
  looking up time zones, and is now done in 40 seconds.

## 3.5.0, 2026-05-18

- The "Change plan" page shows what a change will cost: `preview`.
- `ledger` shares revenue out over cost centres.

## 3.4.1, 2026-04-02

- An account below its plan's minimum of seats is billed for the minimum.

## 3.4.0, 2026-02-23

- Changes of seats are settled like changes of the plan. Until now they counted from the next period.
- Coupons.

## 3.2.0, 2025-11-10

- Reminders skip weekends.

## 3.1.0, 2025-09-01

- Printed handbooks, our first add-on with the reduced tax rate.

## 3.0.0, 2025-06-16

- An invoice has lines. A change of the plan in the middle of a period is settled on the next invoice instead of by
  hand.
