# The access log

One JSON object for each request, on a line of its own, in the order in which the requests were answered:

| Field | Meaning |
| :-- | :-- |
| `at` | When it came, as `2027-02-03T07:15:02.250Z`. |
| `id` | The request id, also in `X-Request-Id`. |
| `method`, `path` | As sent. The query isn't logged, since it can hold an address. |
| `status` | The status of the response. |
| `customer`, `key` | Their ids, or null when the key was not recognised or not needed. |
| `cached` | Whether the answer came from the cache. |

`accesslog.py` keeps the last 10,000 lines in memory for the reports, and hands each line to the function it was given at the
start, which in production writes to disk. Lines are kept for 30 days there.
