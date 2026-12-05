# Retry budgets

Every request handler has a deadline. When it passes, the request is cancelled and the caller gets a 504. A call to
another service that keeps retrying can use up the whole deadline by itself. This note says how to work out, from the
code and settings alone, the longest one outbound call can take in production, and which deadline it has to fit in.

## Call sites

An outbound call site is a call to an operation of a service client, written in a method of a request handler class.

- A request handler class derives from `service_base.Handler`, directly or through a service's own base class. Jobs
  (classes deriving from `service_base.Job`), tests and module-level functions are not request handlers, even when they
  call the same clients.
- A service client derives from `retrying.Client`, and its operations are its public methods. A handler creates its
  clients in `__init__` and keeps each in an attribute. A call is written `self.<attribute>.<operation>(...)`, or
  `retry_call(self.<attribute>.<operation>, ...)` with `retry_call` from `retrying.helpers`, which is also a call site
  of that operation.
- A call site is named by four values:
  - `service`: the service's folder under `services/`, such as `billing`.
  - `file`: the path of the handler's file from the repository root, with `/` between folders, such as
    `services/billing/billing/handlers/create_charge.py`. Each handler file holds one handler class.
  - `function`: the name of the method the call is written in, without the class name, such as `handle`.
  - `callee`: the client's `name` attribute, a dot, and the operation, such as `ledger.post_entry`. The attribute the
    handler keeps the client in can have another name.
- Calls with the same four values are one entry.

## The settings of an operation in production

A service's settings are its `service.yaml` with `config/production.yaml` laid over it: a mapping in both files is
merged key by key, and any other value in `production.yaml` replaces the one in `service.yaml`. `config/staging.yaml`
and `config/development.yaml` never apply in production.

An operation's retry settings start from the defaults in `RetryPolicy`, in `libs/retrying/retrying/policy.py`. Then the
keys set directly under `clients.<name>` in the merged settings replace those defaults, and then the keys under
`clients.<name>.operations.<operation>` replace those. So a key set for one operation in `service.yaml` wins over the
same key set for the whole client in `production.yaml`.

The keys are `attempts`, `timeout_seconds` or `timeout_ms`, `backoff_seconds` or `backoff_ms`, `backoff_multiplier`,
and `max_backoff_seconds` or `max_backoff_ms`. Each service writes every time in its settings files in one unit. Other
keys, such as `base_url` or `pool_size`, don't change how long a call takes.

When an operation's code passes `attempts=` or `timeout_seconds=` to `self._call`, that value replaces the one from the
settings.

## The longest one call can take

One `self._call` with `a` attempts, timeout `t`, backoff `b`, multiplier `m` and largest backoff `c` takes at most

    a * t + (the sum, for k from 1 to a - 1, of min(b * m ** (k - 1), c))

Every attempt runs to its timeout, and the client waits the backoff before each attempt after the first.

- An operation whose code makes its `self._call` again after an error, in a loop of `range(n)`, takes at most `n` times
  the time of one `self._call`.
- `retry_call(fn, ...)` calls `fn` up to `attempts` times and sleeps `pause_seconds` between tries, so it takes at
  most `attempts * (the time of fn) + (attempts - 1) * pause_seconds`. An argument the call leaves out takes the
  default in the signature of `retry_call`.
- A call inside a loop over items, such as `for item in body.get("items", []):`, is judged as one call. That loop is
  not a retry.
- Nothing else counts: no network time, no time spent in the handler's own code, no other call the handler makes.

## The deadline of a handler

The first of these that is set:

1. `handlers.<class name>.deadline_seconds` or `deadline_ms` in the merged settings.
2. `deadline_seconds` or `deadline_ms` set in the handler class itself, or else in the nearest class it derives from.
3. `deadline_seconds` of `service_base.Handler`, in `libs/service_base/service_base/handler.py`.

## Over budget

A call site is over budget when the longest its call can take is greater than its handler's deadline. A time equal to
the deadline is within it. Don't round anywhere.

