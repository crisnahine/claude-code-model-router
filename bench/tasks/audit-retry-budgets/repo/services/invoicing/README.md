# invoicing

Owned by team-revenue. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /invoices/{id}/cancel`: `CancelInvoiceHandler` in `handlers/cancel_invoice.py`
- `POST /invoices/export`: `ExportInvoicesHandler` in `handlers/export_invoices.py`
- `POST /reminders/export`: `ExportRemindersHandler` in `handlers/export_reminders.py`
- `GET /invoices/{id}`: `GetInvoiceHandler` in `handlers/get_invoice.py`
- `PATCH /invoices/{id}`: `UpdateInvoiceHandler` in `handlers/update_invoice.py`

## Calls out to

- `billing`
- `tax`
- `documents`
- `mail_relay`
- `ledger`

## Running it

```
APP_ENV=development python -m service_base.serve invoicing
```
