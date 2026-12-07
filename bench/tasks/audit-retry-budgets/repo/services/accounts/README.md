# accounts

Owned by team-identity. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /accounts/{id}/cancel`: `CancelAccountHandler` in `handlers/cancel_account.py`
- `POST /members/{id}/cancel`: `CancelMemberHandler` in `handlers/cancel_member.py`
- `POST /accounts/export`: `ExportAccountsHandler` in `handlers/export_accounts.py`
- `GET /accounts`: `ListAccountsHandler` in `handlers/list_accounts.py`
- `PATCH /members/{id}`: `UpdateMemberHandler` in `handlers/update_member.py`

## Calls out to

- `identity`
- `notifications`
- `billing`
- `documents`

## Running it

```
APP_ENV=development python -m service_base.serve accounts
```
