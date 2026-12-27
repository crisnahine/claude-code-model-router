# labdesk

Labdesk takes the results from the analysers of the laboratory at Tornmere hospital, lets the laboratory look at them, and hands
them to the wards.

| Path | What it is |
| :-- | :-- |
| `src/intake/` | Reads the analysers' messages and stores samples, results and controls |
| `src/results/` | What can happen with a result: hold, release, correct, and the critical ones to phone |
| `src/auto/` | Automatic release |
| `src/reports/` | The ward's list, the daily figures and how long results take |
| `src/api/` | The routes, for the screens in the laboratory and on the wards |
| `src/store.js` | Everything that is kept |
| `docs/` | How it is meant to work |

`npm start` starts the service, and `npm test` runs the tests. Node 22, no packages.
