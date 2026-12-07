# ledger

Owned by team-revenue. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /entries/{id}/approve`: `ApproveEntryHandler` in `handlers/approve_entry.py`
- `POST /periods/{id}/cancel`: `CancelPeriodHandler` in `handlers/cancel_period.py`
- `POST /periods`: `CreatePeriodHandler` in `handlers/create_period.py`
- `GET /periods/{id}`: `GetPeriodHandler` in `handlers/get_period.py`
- `GET /entries`: `ListEntriesHandler` in `handlers/list_entries.py`
- `PATCH /entries/{id}`: `UpdateEntryHandler` in `handlers/update_entry.py`

## Calls out to

- `exchange_rates`
- `accounts`
- `documents`

## Running it

```
APP_ENV=development python -m service_base.serve ledger
```
