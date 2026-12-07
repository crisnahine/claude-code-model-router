# retrying

`Client` is the base of every client of another service. A subclass sets `name`, which picks its settings from
`clients.<name>`, and makes each call with `self._call(operation, payload)`. `RetryPolicy` holds the defaults.

`retry_call` in `retrying.helpers` retries a whole call from the caller's side.
