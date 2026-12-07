# reviews

Owned by team-catalog. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /reports/{id}/cancel`: `CancelReportHandler` in `handlers/cancel_report.py`
- `POST /reviews/{id}/cancel`: `CancelReviewHandler` in `handlers/cancel_review.py`
- `POST /reviews`: `CreateReviewHandler` in `handlers/create_review.py`
- `POST /reports/export`: `ExportReportsHandler` in `handlers/export_reports.py`
- `GET /reviews/{id}`: `GetReviewHandler` in `handlers/get_review.py`
- `GET /reviews`: `ListReviewsHandler` in `handlers/list_reviews.py`

## Calls out to

- `catalog`
- `orders`
- `accounts`
- `notifications`

## Running it

```
APP_ENV=development python -m service_base.serve reviews
```
