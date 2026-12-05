# coupons

Owned by team-growth. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /redemptions/{id}/approve`: `ApproveRedemptionHandler` in `handlers/approve_redemption.py`
- `POST /coupons/{id}/cancel`: `CancelCouponHandler` in `handlers/cancel_coupon.py`
- `POST /redemptions/{id}/cancel`: `CancelRedemptionHandler` in `handlers/cancel_redemption.py`
- `POST /redemptions/export`: `ExportRedemptionsHandler` in `handlers/export_redemptions.py`
- `GET /redemptions/{id}`: `GetRedemptionHandler` in `handlers/get_redemption.py`
- `POST /redemptions/{id}/sync`: `SyncRedemptionHandler` in `handlers/sync_redemption.py`

## Calls out to

- `accounts`
- `orders`
- `loyalty`

## Running it

```
APP_ENV=development python -m service_base.serve coupons
```
