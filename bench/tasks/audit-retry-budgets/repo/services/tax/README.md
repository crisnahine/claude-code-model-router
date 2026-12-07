# tax

Owned by team-revenue. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /filings/{id}/approve`: `ApproveFilingHandler` in `handlers/approve_filing.py`
- `POST /filings/{id}/cancel`: `CancelFilingHandler` in `handlers/cancel_filing.py`
- `POST /filings/export`: `ExportFilingsHandler` in `handlers/export_filings.py`
- `GET /rates`: `ListRatesHandler` in `handlers/list_rates.py`
- `POST /filings/{id}/sync`: `SyncFilingHandler` in `handlers/sync_filing.py`
- `POST /rates/{id}/sync`: `SyncRateHandler` in `handlers/sync_rate.py`
- `PATCH /rates/{id}`: `UpdateRateHandler` in `handlers/update_rate.py`

## Calls out to

- `geo`
- `exchange_rates`
- `address_check`

## Running it

```
APP_ENV=development python -m service_base.serve tax
```
