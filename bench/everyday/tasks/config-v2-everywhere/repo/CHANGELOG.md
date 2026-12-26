# Changes

## 2026.11

- `sorting`: production sends next-day parcels of 2 to 8 kg for London and the South East to chute 9 until the new slide is in.
- `sorting`: the Isle of Wight has its chute back in production.
- `intake`: Hedgerow Local takes parcels in the North, on trial.
- `billing`: the office is closed from 25 December to 1 January, so invoices fall due after it.

## 2026.10

- `tracking` runs on config v2, as the pilot for the others.
- `confkit.v2`: a list of objects can be read with `array()`.
- `retention`: accounts 10231 and 10318 are on hold in production.

## 2026.09

- `notices`: a text for a damaged parcel, and one that asks how we did.
- `notices`: the pause between attempts grows by a factor of 4 in production, after the mail host cut us off twice.
- `month_end`: the file has a line for each VAT rate.

## 2026.07

- `rates`: new prices for production from 1 July. No parcel costs more than 240 pounds before extras.
- `rates`: the fuel surcharge is 14.25 percent in production.
- `intake`: Brackenhurst Couriers has closed and is out of production.

## 2026.06

- `sorting`: parcels abroad go to chute 12, for the customs desk.
- `sorting`: the belt stops for 90 seconds between two waves.

## 2026.05

- `sorting`: what is over 25 kg goes to chute 11.
- `retention`: a kind of record that the schedule doesn't name is kept for a year.

## 2026.03

- `rates`: a timeout meant as seconds was read as milliseconds, and the counter app got no prices for a morning. This is what started config v2.
