# payments

Owned by team-payments. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /payments/{id}/approve`: `ApprovePaymentHandler` in `handlers/approve_payment.py`
- `POST /payouts/{id}/approve`: `ApprovePayoutHandler` in `handlers/approve_payout.py`
- `POST /payments`: `CreatePaymentHandler` in `handlers/create_payment.py`
- `GET /payouts/{id}`: `GetPayoutHandler` in `handlers/get_payout.py`
- `GET /payouts`: `ListPayoutsHandler` in `handlers/list_payouts.py`

## Calls out to

- `fraud`
- `ledger`
- `exchange_rates`
- `accounts`

## Running it

```
APP_ENV=development python -m service_base.serve payments
```
