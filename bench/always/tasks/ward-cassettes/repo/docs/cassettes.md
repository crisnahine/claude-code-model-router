# Cassettes

From January on we send each ward one cassette a day, with every dose for the next 24 hours laid out by patient. This page is what the
wards and we agreed on.

## 1. Commands

| Command | What it does |
| :-- | :-- |
| `cassette plan <ward> <day>` | works the cassette out and prints it. Changes nothing |
| `cassette fill <ward> <day>` | does the same, takes the pieces out of the stock and keeps the cassette |
| `cassette show <ward> <day>` | prints a cassette that was filled, as it is now |
| `cassette return <ward> <day> <file>` | books in what came back from the ward (section 7) |

A cassette that was filled is kept in the data folder as `cassettes/<ward>-<day>.json`, just as `show` prints it.

1.1. A ward that we don't have is refused as `unknown-ward`, and a day that isn't in the calendar as `bad-day`, by all four.

1.2. A cassette is filled once. `plan` and `fill` refuse one that was filled before as `already-filled`. `show` and `return` refuse one that
wasn't as `not-filled`.

1.3. `fill` refuses a cassette whose time has begun as `too-late`: it can be filled before its `from`, and not from that moment on. If it
was filled before, that comes first. `plan` doesn't look at the clock.

## 2. What is in a cassette

It has these fields and no others. This one is made up, with other batches than `data/` has:

```json
{
  "ward": "N2",
  "day": "2027-01-11",
  "from": "2027-01-11T14:00",
  "to": "2027-01-12T14:00",
  "doses": [
    {
      "prescription": "RX-2003", "patient": "P-118", "bed": "04", "due": "2027-01-11T20:00", "dose": 7.5,
      "pieces": [
        { "article": "A-103", "lot": "K7781", "count": 1, "half": false },
        { "article": "A-103", "lot": "K7790", "count": 1, "half": true }
      ]
    }
  ],
  "handouts": [
    { "prescription": "RX-2011", "patient": "P-118", "bed": "04", "due": "2027-01-12T08:00", "dose": 10, "keep": "safe" }
  ],
  "left": [
    { "prescription": "RX-2007", "patient": "P-121", "bed": "07", "due": "2027-01-11T18:00", "dose": 40, "reason": "away" }
  ]
}
```

2.1. The cassette of a day runs from the ward's `cassetteFrom` on that day up to the same time on the next day. A dose that is due at that last
moment belongs to the next cassette.

2.2. It is for the patients who are on the ward now. Every dose of theirs that is due in this time ([prescriptions.md](prescriptions.md)) is in
exactly one of the three lists.

2.3. All three are sorted by bed, then by the time at which the dose is due, then by the number of the prescription.

## 3. What is left out

The first of these that fits is the `reason`:

1. `paused`: the dose falls into a pause of the prescription.
2. `away`: the patient is away then.
3. `fasting`: the patient is fasting then. This is for tablets and capsules only, and never for a critical prescription.
4. `cannot-be-made`: no pieces come to this dose (section 4), however many we had.
5. `out-of-stock`: with more in stock they would.

What is kept `cold` or in the `safe` doesn't go into the cassette. A nurse fetches it, and it is booked then. It is listed under `handouts`
with its `keep`, unless 1, 2 or 3 fits.

## 4. The pieces of a dose

4.1. A dose is made of the articles with the substance and the form of the prescription. Its pieces come to exactly the dose, never to a little
more or less.

4.2. There are six pieces at most. One of them may be half a piece, if its article can be cut. The other half is thrown away, so
half a piece takes a whole one out of the stock.

4.3. When there are several ways, we take the first by this order, out of those that the stock is enough for:

- fewer pieces before more, where a half counts as a piece,
- then no half before a half,
- then more whole pieces of the highest strength, then more of the next one, and so on down.

4.4. `pieces` has one entry for each batch that is used, and one of its own for the half (`half`: true, with `count` 1). The highest strength comes
first. Within an article come the whole pieces, batch by batch in the order of 5.2, and then the half.

## 5. The batches

5.1. A batch can be used when it is `free`, and when it may still be used on the day of `to`, on which the cassette ends.

5.2. Of the batches of an article the one that expires first is used first. Of two that expire on the same day, it's the one that was received
first, and then the one whose lot comes first. The pieces of a dose may come from several batches. The whole pieces are taken before the
half.

5.3. The `reserve` of an article stays here: the pieces in the batches that can be used never fall below it for a cassette. The doses of a
critical prescription may take the reserve too. It is a number of pieces, not particular ones, so it doesn't change 5.2.

## 6. Who comes first

What is in stock goes to the doses in this order: first all doses of critical prescriptions, then all others. Within both, the one that is
due earlier comes first, then the lower bed, then the lower number of the prescription. A dose that can't be had takes nothing, and the
next one gets its turn.

`fill` books one movement for each batch with everything that this cassette takes out of it: `kind` is `cassette`, `ref` is the ward and the
day, such as `N2 2027-01-11`. The movements are in the order of the articles, and then of the lots.

## 7. What comes back

7.1. The file is a JSON list of `{"prescription": ..., "due": ...}`, one for each dose from `doses` that came back unopened.

7.2. Its whole pieces go back into the batches that they came from. Half pieces are destroyed. So are the pieces of a batch that is blocked
by now, or that may not be used any more on the day of the return.

7.3. The command prints `{"back": [...], "destroyed": [...]}`. Each entry has `article`, `lot` and `count`, with one entry for a batch in each of
the two, sorted by article and then by lot. A half counts as one piece here.

7.4. What goes back gets one movement for each batch, `kind` `return`, with the same `ref` as in section 6 and in the same order. What is
destroyed gets none, because it left the stock when the cassette was filled.

7.5. The dose in the kept cassette gets the field `returned` with the time of the return. The other doses don't have this field.

7.6. A dose that isn't in `doses` is refused as `unknown-dose`, and one that came back before as `already-returned`. The same dose twice in one
file counts as that too. The first entry of the file that can't be booked decides, and then nothing of the file is booked.
