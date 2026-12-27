# tenants

The people who rent from us, and those who would like to.

| Method | For whom |
| :-- | :-- |
| `get(caller, tenant_id)` | The tenant, or `tenants.view` |
| `sensitive(caller, tenant_id)` | The tenant, or `tenants.sensitive` |
| `search(caller, text)` | `tenants.view` |
| `export(caller, fields, status=None)` | `tenants.export`. CSV |
| `add(caller, name, **fields)` | `tenants.edit`. The new id |
| `update(caller, tenant_id, **fields)` | `tenants.edit`, or the tenant for `email` and `phone` |
| `merge(caller, keep_id, drop_id)` | `tenants.merge` with `tenants.edit` |
| `close(caller, tenant_ids)` | `tenants.edit` |
| `erase(caller, tenant_id)` | `tenants.erase`, once the tenant is closed |

- Values are tidied before they are stored: spaces, the case of an e-mail address, the dashes of a phone number. `+44 7700 900-123` and `+447700900123` are the same number.
- Two entries for one person come from the applicants' form. `merge` fills the gaps of the older one and never overwrites.
- `support_needs` is what a visitor must know: a wheelchair, a dog, a person who is afraid of strangers. Only managers see it in full. The office asks them.
