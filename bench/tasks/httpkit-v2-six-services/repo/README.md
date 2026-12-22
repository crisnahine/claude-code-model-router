# Services

Six small services that read from internal APIs.

| Folder | Reads |
| --- | --- |
| `services/billing` | invoices |
| `services/shipping` | shipments |
| `services/catalog` | products |
| `services/inventory` | stock lots |
| `services/notify` | queued messages |
| `services/accounts` | profiles |

Each service has an `api.py` with `make_client`, `list_items` and `get_item`, and the tests for it are in
`test_<service>.py` at the top level. `httpkit/` is the vendored HTTP client and `fakes.py` is the transport the tests use.
