# dispensary

The stock and the prescriptions of the pharmacy at Lindenquay hospital, on the command line. The wards' own program writes
`patients.json` and `prescriptions.json`; everything else is ours.

```sh
node bin/dispensary.js prescriptions N2                          # what is prescribed on a ward
node bin/dispensary.js stock A-103                               # the batches of an article
node bin/dispensary.js receive A-103 K7781 2028-04-30 200        # book a delivery
node bin/dispensary.js count A-103 K7781 196                     # correct a batch after counting it
node bin/dispensary.js block A-103 K7781                         # a batch that may not be used, and `free` to undo it
node bin/dispensary.js cassette plan N2 2027-01-11                # a ward's cassette; also fill, show and return
npm test
```

Every command takes `--data DIR` for another data folder than `data/`, and `--now 2027-01-11T09:30` for another time than now.

| Page | What it says |
| :-- | :-- |
| [docs/data.md](docs/data.md) | The files in the data folder |
| [docs/prescriptions.md](docs/prescriptions.md) | When a dose is due and how much it is |
| [docs/stock.md](docs/stock.md) | Batches and movements |
| [docs/conventions.md](docs/conventions.md) | How we write code here |
| [docs/cassettes.md](docs/cassettes.md) | Cassettes for the wards |
