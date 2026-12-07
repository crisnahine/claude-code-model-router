# fraud

Owned by team-risk. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /assessments/{id}/approve`: `ApproveAssessmentHandler` in `handlers/approve_assessment.py`
- `POST /cases/{id}/approve`: `ApproveCaseHandler` in `handlers/approve_case.py`
- `POST /cases/export`: `ExportCasesHandler` in `handlers/export_cases.py`
- `GET /cases/{id}`: `GetCaseHandler` in `handlers/get_case.py`
- `GET /assessments`: `ListAssessmentsHandler` in `handlers/list_assessments.py`
- `GET /cases`: `ListCasesHandler` in `handlers/list_cases.py`
- `POST /assessments/{id}/sync`: `SyncAssessmentHandler` in `handlers/sync_assessment.py`

## Calls out to

- `accounts`
- `geo`
- `orders`
- `payments`

## Running it

```
APP_ENV=development python -m service_base.serve fraud
```
