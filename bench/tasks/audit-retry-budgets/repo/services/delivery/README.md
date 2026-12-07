# delivery

Owned by team-logistics. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /slots/{id}/approve`: `ApproveSlotHandler` in `handlers/approve_slot.py`
- `POST /routes`: `CreateRouteHandler` in `handlers/create_route.py`
- `POST /routes/export`: `ExportRoutesHandler` in `handlers/export_routes.py`
- `POST /slots/export`: `ExportSlotsHandler` in `handlers/export_slots.py`
- `POST /slots/{id}/sync`: `SyncSlotHandler` in `handlers/sync_slot.py`

## Calls out to

- `geo`
- `orders`
- `notifications`
- `address_check`

## Running it

```
APP_ENV=development python -m service_base.serve delivery
```
