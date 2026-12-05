# checkout

Owned by team-checkout. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /carts/{id}/approve`: `ApproveCartHandler` in `handlers/approve_cart.py`
- `POST /carts/{id}/cancel`: `CancelCartHandler` in `handlers/cancel_cart.py`
- `POST /sessions/{id}/cancel`: `CancelSessionHandler` in `handlers/cancel_session.py`
- `POST /carts/export`: `ExportCartsHandler` in `handlers/export_carts.py`
- `GET /carts`: `ListCartsHandler` in `handlers/list_carts.py`
- `POST /carts/{id}/sync`: `SyncCartHandler` in `handlers/sync_cart.py`
- `PATCH /carts/{id}`: `UpdateCartHandler` in `handlers/update_cart.py`

## Calls out to

- `payments`
- `pricing`
- `inventory`
- `tax`
- `fraud`
- `coupons`

## Running it

```
APP_ENV=development python -m service_base.serve checkout
```
