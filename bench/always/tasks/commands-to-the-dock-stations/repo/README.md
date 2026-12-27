# Dockline

Varnmouth hires out town bikes at 46 dock stations. Each station has a small controller that unlocks a bike, locks one
in, and knows what stands in its docks. Dockline is what talks to them: the app at the counter, the phones of the
customers and the round at night all go through it.

Node 22, no packages. `npm test` runs the tests.

| Where | What |
| :-- | :-- |
| `src/dispatcher.js` | Everything that is said to a station goes through here |
| `src/link.js` | The way to the stations, over the gateway |
| `src/clock.js` | The time, and timers |
| `src/hire.js` | A bike goes out, a bike comes in |
| `src/night.js`, `bin/night.js` | The round that asks all stations what they hold |
| `docs/stations.md` | What a station understands and how it behaves |
| `docs/dispatcher.md` | What the dispatcher has to do |
