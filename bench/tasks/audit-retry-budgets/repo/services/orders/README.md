# orders

Owned by team-checkout. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /orders/{id}/cancel`: `CancelOrderHandler` in `handlers/cancel_order.py`
- `POST /rmas`: `CreateRmaHandler` in `handlers/create_rma.py`
- `POST /rmas/export`: `ExportRmasHandler` in `handlers/export_rmas.py`
- `GET /orders/{id}`: `GetOrderHandler` in `handlers/get_order.py`
- `POST /orders/{id}/sync`: `SyncOrderHandler` in `handlers/sync_order.py`
- `PATCH /rmas/{id}`: `UpdateRmaHandler` in `handlers/update_rma.py`

## Calls out to

- `inventory`
- `payments`
- `shipping`
- `notifications`
- `pricing`

## Running it

```
APP_ENV=development python -m service_base.serve orders
```
