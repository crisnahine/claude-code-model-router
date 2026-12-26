# Tarnbrook booking platform

Tarnbrook runs the ticket shop of nine small ferry operators. Each operator is a tenant with its own name, colours and
fares; they share one code base, one database and one set of feature flags.

| Folder | What is in it |
| :-- | :-- |
| `services/` | The Python services: booking, pricing, search, payments, billing and notifications. |
| `jobs/` | What runs on a timer: fares for the next half year, expired holds. |
| `web/` | The ticket shop in the browser, in TypeScript. |
| `apps/mobile/` | The release list of the mobile app. Its code is in a repository of its own. |
| `libs/flagkit/` | The Python client of the flag service. The browser's client is `web/src/flags/client.ts`. |
| `flags/` | The flag registry and the export of the flag service's history. |
| `docs/` | How we work with flags, and the page of each experiment. |

## Regions

Production is split in three regions, named after the ports they serve: `north`, `west` and `isles`. A flag has a
percentage in each region. Staging has the same three regions, and nobody but us uses it.

## Running the tests

`python3 -m unittest discover tests`
