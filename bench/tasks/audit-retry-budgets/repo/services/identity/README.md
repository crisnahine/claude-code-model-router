# identity

Owned by team-identity. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /logins/{id}/approve`: `ApproveLoginHandler` in `handlers/approve_login.py`
- `POST /logins`: `CreateLoginHandler` in `handlers/create_login.py`
- `POST /logins/export`: `ExportLoginsHandler` in `handlers/export_logins.py`
- `GET /tokens`: `ListTokensHandler` in `handlers/list_tokens.py`
- `PATCH /tokens/{id}`: `UpdateTokenHandler` in `handlers/update_token.py`

## Calls out to

- `accounts`
- `sms_gateway`
- `mail_relay`

## Running it

```
APP_ENV=development python -m service_base.serve identity
```
