# The parts

| Module | What it does |
| :-- | :-- |
| `bin/gantry.js` | Reads the settings, makes the real parts and starts them. |
| `gantry/desk.js` | The relays that are on air: starts and stops them. |
| `gantry/relay.js` | One programme on its way to one partner. |
| `gantry/night.js` | The files of all recordings of a day. |
| `gantry/files.js` | The files of one recording. |
| `gantry/encoder-pool.js` | Shares out the sessions of the box. |
| `gantry/box.js` | Speaks to the encoder box. |
| `gantry/store.js` | The folders with the recordings and the files. |
| `gantry/clock.js` | The clock of the machine. |
| `gantry/errors.js` | Errors that somebody can act on. |

There is one pool in the process, and `desk.js` and `night.js` both get that one. The night's work goes on until the morning, so
there are always hours in which it and the relays want encoders at the same time.

## Putting them together

    const pool = new EncoderPool({ box, clock, sessions, forLive, patience, idle });
    const desk = new Desk({ pool, partners });
    await runNight(day, { pool, store, clock, say });

A test gives its own `box`, `clock`, `partners` and `store`. `tests/helpers.js` has some that do at once whatever they are asked.
We also have a rig with a box that is slow or fails when it is told to, and with a clock that stands until somebody moves it, and
that's what a new version has to pass before it goes near the real box.

A clock has `now()` in milliseconds, `setTimeout(fn, ms)`, which gives a handle, and `clearTimeout(handle)`.
