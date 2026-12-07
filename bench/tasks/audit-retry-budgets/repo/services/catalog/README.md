# catalog

Owned by team-catalog. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /variants/{id}/cancel`: `CancelVariantHandler` in `handlers/cancel_variant.py`
- `POST /variants`: `CreateVariantHandler` in `handlers/create_variant.py`
- `POST /variants/export`: `ExportVariantsHandler` in `handlers/export_variants.py`
- `GET /products/{id}`: `GetProductHandler` in `handlers/get_product.py`
- `GET /variants/{id}`: `GetVariantHandler` in `handlers/get_variant.py`
- `PATCH /products/{id}`: `UpdateProductHandler` in `handlers/update_product.py`
- `PATCH /variants/{id}`: `UpdateVariantHandler` in `handlers/update_variant.py`

## Calls out to

- `pricing`
- `inventory`
- `media`
- `search`

## Running it

```
APP_ENV=development python -m service_base.serve catalog
```
