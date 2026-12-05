# search

Owned by team-catalog. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /queries/{id}/approve`: `ApproveQueryHandler` in `handlers/approve_query.py`
- `POST /queries/{id}/cancel`: `CancelQueryHandler` in `handlers/cancel_query.py`
- `POST /synonyms/{id}/cancel`: `CancelSynonymHandler` in `handlers/cancel_synonym.py`
- `POST /queries`: `CreateQueryHandler` in `handlers/create_query.py`
- `POST /synonyms/{id}/sync`: `SyncSynonymHandler` in `handlers/sync_synonym.py`
- `PATCH /synonyms/{id}`: `UpdateSynonymHandler` in `handlers/update_synonym.py`

## Calls out to

- `catalog`
- `media`
- `pricing`

## Running it

```
APP_ENV=development python -m service_base.serve search
```
