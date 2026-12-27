# Reading a flag

The flag service keeps one percentage for each flag, environment and region, plus overrides for single tenants. The
clients fetch the whole set every 20 seconds and answer from memory.

## Python

```python
from flagkit import flags

if flags.is_on("search.ferry-only", fallback=True, tenant=ctx.tenant, region=ctx.region):
    ...
```

`fallback` is the answer when the client has never reached the flag service, which happens when a process starts during
an outage. Leave it out and it is `False`.

`services/common/gate.py` has a decorator for a whole function, `@gated(key, fallback=..., otherwise=...)`. It has the
same fallback, and the same default.

Keys used in more than one place are constants in `services/common/flag_keys.py`.

## TypeScript

```ts
import { isOn } from "./flags/client";

if (isOn("search.ferry-only", { fallback: true })) { ... }
```

The second argument can be left out, and the fallback is then `false`. Shared keys are in `web/src/flags/keys.ts`.

## Changing a key

Add the new key to the registry, and put the old one in `formerly`. The flag service copies the percentages, and both
clients answer for the old key as they do for the new one. So there is no hurry to change the code.

## New flags

A new flag needs an owner, a kind and one line that says what it does. The kinds are:

| Kind | For |
| :-- | :-- |
| `release` | New code that we turn on step by step. It should be gone two quarters later. |
| `experiment` | A test with a page in `docs/experiments/` and an end date. |
| `ops` | A kill switch, for the people on call. |
| `plan` | A part of the product that some tenants pay for. |

Name what the code needs in `requires`: a flag that makes no sense while another one is off. The flag service doesn't
look at it, but it is what the review goes by.
