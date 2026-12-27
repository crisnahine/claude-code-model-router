# The weather office

One request for each batch: `POST`, with the readings as a JSON list, our key in `x-station-key` and the id of the batch in
`idempotency-key`. The office takes a batch once, however often it comes with the same id.

| Answer | What it means | The error of `send` |
| :-- | :-- | :-- |
| 2xx, `{ "receipt": "..." }` | It has the batch. | |
| 429, with `retry-after` in seconds | Too much at the moment. | has `retryAfter` in milliseconds |
| any other 4xx | It will never take this batch. | has `final: true` |
| 5xx, or no answer | Something is broken there, or on the way. | |
