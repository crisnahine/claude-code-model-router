# recommendations

Owned by team-growth. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /feeds/{id}/cancel`: `CancelFeedHandler` in `handlers/cancel_feed.py`
- `GET /experiments/{id}`: `GetExperimentHandler` in `handlers/get_experiment.py`
- `GET /feeds/{id}`: `GetFeedHandler` in `handlers/get_feed.py`
- `GET /experiments`: `ListExperimentsHandler` in `handlers/list_experiments.py`
- `GET /feeds`: `ListFeedsHandler` in `handlers/list_feeds.py`
- `POST /experiments/{id}/sync`: `SyncExperimentHandler` in `handlers/sync_experiment.py`
- `POST /feeds/{id}/sync`: `SyncFeedHandler` in `handlers/sync_feed.py`

## Calls out to

- `catalog`
- `orders`
- `search`
- `accounts`

## Running it

```
APP_ENV=development python -m service_base.serve recommendations
```
