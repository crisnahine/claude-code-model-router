# The list of actions

It belongs to the [audit standard](audit-standard.md), which says how to read an event. "Logged" says for which outcomes there is an event. `no_permission` is the reason wherever the caller lacks a permission or isn't the owner, and the other reasons are in the tables. When a call could be refused for several reasons, the one that counts is the first that the code checks.

A target "none" is `None`. "Refused: tenant" means that a refused call has another target than one that is done, since the thing doesn't exist yet. Details are for `done`, `started` and `failed`.

## identity

A user is `<kind>:<id>` from the table `users`, such as `staff:S-104`, `tenant:T-2001` or `contractor:C-31`.

| Method | Action | Logged | Target | Details | Reasons |
| :-- | :-- | :-- | :-- | :-- | :-- |
| `sign_in` | `session.start` | done, refused | the user, or none when no user has the address | | `unknown_user`, `disabled`, `locked`, `wrong_password` |
| `sign_in`, when it locks the account | `user.lock` | done | the user | | |
| `sign_out` | `session.end` | done | the user | | |
| `change_password` | `user.password` | done, refused | the user whose password it is | `sessions_ended`: how many | `acting_for`, `wrong_password` |
| `users` | `user.list` | refused | none | | |
| `set_role` | `user.role` | done, refused | the user | `from`, `to`: the roles | `own_account` |
| `disable` | `user.disable` | done, refused | the user | `sessions_ended`: how many | `own_account` |
| `enable` | `user.enable` | done, refused | the user | | `own_account` |
| `create_api_key` | `api_key.create` | done, refused | `api_key:<id>`. Refused: none | | |
| `revoke_api_key` | `api_key.revoke` | done, refused | `api_key:<id>` | | |

- In `sign_in` and `sign_out` there is no caller. The actor is the user once the password was right, and the user of the session that ends. For a refusal it is `nobody`, whoever the address belongs to.
- `user.lock` is the one event for something that happens on the way. It comes right after the `session.start` of the wrong password that locks the account, in the same transaction and with the same request. Its actor is `service:identity`.
- An API key that isn't the caller's is refused with `no_permission`.

## tenants

| Method | Action | Logged | Target | Details | Reasons |
| :-- | :-- | :-- | :-- | :-- | :-- |
| `add` | `tenant.add` | done, refused | `tenant:<id>`. Refused: none | | |
| `get` | `tenant.view` | refused | `tenant:<id>` | | |
| `sensitive` | `tenant.view_sensitive` | done, refused | `tenant:<id>` | | |
| `search` | `tenant.search` | refused | none | | |
| `export` | `tenant.export` | done, refused | none | `count`: how many tenants, `fields`: the names of the fields, sorted | |
| `update` | `tenant.update` | done, refused | `tenant:<id>` | `fields`: the names of the fields that have another value now, sorted. When the status is one of them, `status_from` and `status_to` too | `field_not_allowed` |
| `merge` | `tenant.merge` | done, refused | the tenant that stays | `merged`: the one that went, as `tenant:<id>` | |
| `close` | `tenant.close` | done, for each tenant that it closes, refused | `tenant:<id>`. Refused: none | | |
| `erase` | `tenant.erase` | done, refused | `tenant:<id>` | | `still_open` |

- An export is logged when it is empty, too: the count is 0.
- `field_not_allowed` is for tenants, and for staff who act for them, who want to change more than a tenant can.

## payments

| Method | Action | Logged | Target | Details | Reasons |
| :-- | :-- | :-- | :-- | :-- | :-- |
| `balance` | `account.view` | refused | `tenant:<id>` | | |
| `bank_details` | `bank_details.view` | done, refused | `tenant:<id>` | | |
| `set_bank_details` | `bank_details.change` | done, refused | `tenant:<id>` | `fields`: the names of the fields that have another value now, sorted | `acting_for` |
| `record` | `payment.record` | done, refused | `payment:<id>`. Refused: `tenant:<id>` | `amount_pence`, `tenant`: as `tenant:<id>` | |
| `refund` | `payment.refund` | outside, refused | `payment:<id>` | `amount_pence`, `refund`: as `refund:<id>` | `over_limit`, and for failed `bank_error` |
| `collect_rent` | `rent.collect` | outside, for each tenant, refused | `tenant:<id>`. Refused: none | `amount_pence` | for failed `bank_error` |

## repairs

| Method | Action | Logged | Target | Details | Reasons |
| :-- | :-- | :-- | :-- | :-- | :-- |
| `open` | `ticket.open` | done, refused | `ticket:<id>`. Refused: `tenant:<id>` | `priority` | |
| `ticket` | `ticket.view` | refused | `ticket:<id>` | | |
| `access_code` | `ticket.view_access_code` | done, refused | `ticket:<id>` | | `not_assigned` |
| `assign` | `ticket.assign` | done, refused | `ticket:<id>` | `from`, `to`: the contractors, as `contractor:<id>`, or `None` for nobody | |
| `set_status` | `ticket.status` | done, refused | `ticket:<id>` | `from`, `to`: the states | `not_assigned` |
| `add_note` | `ticket.note` | done, refused | `ticket:<id>` | | |
| `close_stale` | `ticket.status` | done, for each ticket that it closes, refused | `ticket:<id>`. Refused: none | as for `set_status` | |

- `not_assigned` is for contractors, where the code tells them that the ticket isn't theirs.

## documents

| Method | Action | Logged | Target | Details | Reasons |
| :-- | :-- | :-- | :-- | :-- | :-- |
| `upload` | `document.upload` | done, refused | `document:<id>`. Refused: `tenant:<id>` | `bytes`, `type` | |
| `documents` | `document.list` | refused | `tenant:<id>` | | |
| `download` | `document.download` | done, refused | `document:<id>` | | |
| `share` | `document.share` | done, refused | `document:<id>` | `days` | |
| `open_link` | `document.open_link` | done, refused | `document:<id>`, or none when no link has the token | | `unknown_link`, `link_expired` |
| `hold` | `document.hold` | done, refused | `document:<id>` | `on`: `True` or `False` | |
| `delete` | `document.delete` | done, refused | `document:<id>` | | `on_hold` |
| `purge` | `document.delete` | done, for each document that it deletes, refused | `document:<id>`. Refused: none | | |

- Whoever opens a link is `nobody`: a link doesn't say who has it.
