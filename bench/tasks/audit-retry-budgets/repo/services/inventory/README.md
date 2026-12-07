# inventory

Owned by team-catalog. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /stocks/{id}/approve`: `ApproveStockHandler` in `handlers/approve_stock.py`
- `POST /transfers/{id}/cancel`: `CancelTransferHandler` in `handlers/cancel_transfer.py`
- `POST /transfers/export`: `ExportTransfersHandler` in `handlers/export_transfers.py`
- `GET /transfers`: `ListTransfersHandler` in `handlers/list_transfers.py`
- `POST /stocks/{id}/sync`: `SyncStockHandler` in `handlers/sync_stock.py`
- `PATCH /stocks/{id}`: `UpdateStockHandler` in `handlers/update_stock.py`

## Calls out to

- `catalog`
- `orders`
- `notifications`

## Running it

```
APP_ENV=development python -m service_base.serve inventory
```
