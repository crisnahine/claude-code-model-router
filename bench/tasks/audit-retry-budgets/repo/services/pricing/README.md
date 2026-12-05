# pricing

Owned by team-catalog. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /rules/{id}/approve`: `ApproveRuleHandler` in `handlers/approve_rule.py`
- `POST /rules`: `CreateRuleHandler` in `handlers/create_rule.py`
- `POST /prices/export`: `ExportPricesHandler` in `handlers/export_prices.py`
- `GET /prices/{id}`: `GetPriceHandler` in `handlers/get_price.py`
- `GET /rules/{id}`: `GetRuleHandler` in `handlers/get_rule.py`

## Calls out to

- `catalog`
- `exchange_rates`
- `coupons`
- `tax`

## Running it

```
APP_ENV=development python -m service_base.serve pricing
```
