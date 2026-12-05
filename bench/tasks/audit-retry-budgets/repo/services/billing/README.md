# billing

Owned by team-revenue. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /credits/{id}/approve`: `ApproveCreditHandler` in `handlers/approve_credit.py`
- `POST /charges`: `CreateChargeHandler` in `handlers/create_charge.py`
- `POST /credits/export`: `ExportCreditsHandler` in `handlers/export_credits.py`
- `GET /charges`: `ListChargesHandler` in `handlers/list_charges.py`
- `GET /credits`: `ListCreditsHandler` in `handlers/list_credits.py`
- `POST /charges/{id}/sync`: `SyncChargeHandler` in `handlers/sync_charge.py`
- `PATCH /charges/{id}`: `UpdateChargeHandler` in `handlers/update_charge.py`

## Calls out to

- `ledger`
- `payments`
- `tax`
- `notifications`
- `accounts`

## Running it

```
APP_ENV=development python -m service_base.serve billing
```
