# shipping

Owned by team-logistics. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /shipments/{id}/approve`: `ApproveShipmentHandler` in `handlers/approve_shipment.py`
- `POST /shipments`: `CreateShipmentHandler` in `handlers/create_shipment.py`
- `GET /labels/{id}`: `GetLabelHandler` in `handlers/get_label.py`
- `GET /shipments`: `ListShipmentsHandler` in `handlers/list_shipments.py`
- `POST /labels/{id}/sync`: `SyncLabelHandler` in `handlers/sync_label.py`

## Calls out to

- `geo`
- `delivery`
- `address_check`
- `documents`

## Running it

```
APP_ENV=development python -m service_base.serve shipping
```
