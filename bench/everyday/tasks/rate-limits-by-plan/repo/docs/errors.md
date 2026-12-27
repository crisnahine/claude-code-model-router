# Errors

An error that comes from the gateway, and not from a service, has a JSON body:

```json
{"error": {"code": "key_expired", "message": "The key expired on 2027-01-31.", "request_id": "r-000017"}}
```

`message` is for people and can change. Programs go by the status and by `code`:

| Status | Code | When |
| --: | :-- | :-- |
| 401 | `key_missing`, `key_unknown`, `key_revoked`, `key_expired` | The key can't be used. |
| 403 | `customer_suspended`, `scope_missing` | The key is good, but not for this. |
| 404 | `route_unknown` | No such path. |
| 405 | `method_not_allowed` | The path is there, but not for this method. `Allow` lists the methods. |
| 413 | `body_too_large` | More than 1 MiB. |
| 415 | `body_not_json` | A body with another content type than JSON. |
| 502 | `upstream_failed` | The service couldn't be reached. |
| 504 | `upstream_timeout` | The service took too long. |

`errors.py` has one class, `GatewayError`, that a step raises with the status, the code and the message, and with headers if
the response needs any.
