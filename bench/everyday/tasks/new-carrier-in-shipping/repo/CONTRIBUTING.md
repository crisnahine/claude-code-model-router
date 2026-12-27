# Working on Packroom

Three people change this code, none of them every week. So we keep it plain, and we keep to a few rules.

## Always

- Money is whole cents in an `int`, from the rate card to the total. No floats. A percentage goes through
  `money.percent`, which rounds half a cent up, and is rounded once, on the sum that the card names.
- Weights are grams and sides are centimetres, both whole numbers.
- No module reads the system's clock. The day or the time comes in as an argument.
- The rate card decides. Where the code, or a habit of another carrier, differs from a card, the card is right.
- What the packers or the office will notice gets a line in `CHANGELOG.md`, under "Unreleased".
- Tests are `unittest`, one file for each thing they test.

## A new carrier

Its code is its name in lower case, such as `ostrevin`. Everything below goes by that code.

1. The rate card goes in `docs/rate-cards/` as we got it. We don't edit cards.
2. A module `packroom/carriers/<code>.py` holds one class with the card's limits and prices, and
   `packroom/carriers/__init__.py` lists it. Prices stand there in cents, as in the card's tables. Limits are the
   attributes and methods of `base.Carrier`, so that a refusal has the reason that `docs/quotes.md` gives it.
3. Each surcharge is a line of its own, with its code from `docs/quotes.md`.
4. What changes without a release stays out of the module:
   - fuel percentages in `config/fuel.json`, each with the first day on which it holds;
   - our account number and the times of the vans in `config/carriers.json`;
   - remote areas in `data/remote/<code>.csv`.
5. `docs/carriers.md` gets a row for it, with every country by its two letters. A country with a weight limit of its own
   is named beside the heaviest parcel.
6. `tests/test_<code>.py` asks `packroom.quotes` for the worked example of the card, if there is one, and for a case of each
   exception in it: every country, option or kind of parcel for which the card has a rule of its own.

## Before you hand it over

Run `python3 -m unittest discover -s tests -t .`. Then run `python3 -m packroom offers` on a file in `samples/` and look at
it: a price that looks odd to a packer usually is.
