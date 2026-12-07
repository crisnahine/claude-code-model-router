# geo

Owned by team-logistics. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /zones/{id}/approve`: `ApproveZoneHandler` in `handlers/approve_zone.py`
- `POST /places`: `CreatePlaceHandler` in `handlers/create_place.py`
- `POST /zones`: `CreateZoneHandler` in `handlers/create_zone.py`
- `GET /places/{id}`: `GetPlaceHandler` in `handlers/get_place.py`
- `GET /places`: `ListPlacesHandler` in `handlers/list_places.py`
- `PATCH /zones/{id}`: `UpdateZoneHandler` in `handlers/update_zone.py`

## Calls out to

- `maps_api`
- `address_check`
- `object_store`

## Running it

```
APP_ENV=development python -m service_base.serve geo
```
