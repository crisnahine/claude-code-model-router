# documents

Owned by team-platform. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /templates`: `CreateTemplateHandler` in `handlers/create_template.py`
- `GET /documents/{id}`: `GetDocumentHandler` in `handlers/get_document.py`
- `GET /documents`: `ListDocumentsHandler` in `handlers/list_documents.py`
- `POST /templates/{id}/sync`: `SyncTemplateHandler` in `handlers/sync_template.py`
- `PATCH /documents/{id}`: `UpdateDocumentHandler` in `handlers/update_document.py`
- `PATCH /templates/{id}`: `UpdateTemplateHandler` in `handlers/update_template.py`

## Calls out to

- `object_store`
- `accounts`
- `mail_relay`

## Running it

```
APP_ENV=development python -m service_base.serve documents
```
