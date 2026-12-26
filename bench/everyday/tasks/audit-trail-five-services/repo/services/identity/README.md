# identity

Who someone is, and what they may do. Staff, tenants and contractors all sign in here with an e-mail address and a password. The API keys are for programs of ours that can't type.

| Method | For whom |
| :-- | :-- |
| `sign_in(email, password, request_id)` | Everyone. A token, or `Refused` with always the same text |
| `sign_out(token, request_id)` | Everyone |
| `who_is(token, request_id)` | The gateway. A `Caller`, or None |
| `change_password(caller, old, new)` | Everyone, for themselves |
| `users(caller)` | `users.manage` |
| `set_role(caller, user_id, role)` | `users.manage`, not for oneself |
| `disable(caller, user_id, note="")`, `enable(caller, user_id)` | `users.manage`, not for oneself |
| `create_api_key(caller, label)` | `keys.manage`. (id, secret) |
| `revoke_api_key(caller, key_id)` | The owner, or `keys.manage` |

- A session lasts ten hours. It ends early when the password changes or the account is disabled.
- Five wrong passwords in a row lock an account for 15 minutes. The right password doesn't help in that time.
- The roles and their permissions are in `ROLES`. A change of a role holds from the next request on, since `who_is` reads it each time.
- `add_user` is for the import and for tests.
