# media

Owned by team-catalog. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /assets/{id}/approve`: `ApproveAssetHandler` in `handlers/approve_asset.py`
- `POST /assets/{id}/cancel`: `CancelAssetHandler` in `handlers/cancel_asset.py`
- `POST /albums/export`: `ExportAlbumsHandler` in `handlers/export_albums.py`
- `POST /assets/{id}/sync`: `SyncAssetHandler` in `handlers/sync_asset.py`
- `PATCH /albums/{id}`: `UpdateAlbumHandler` in `handlers/update_album.py`

## Calls out to

- `object_store`
- `catalog`
- `search`

## Running it

```
APP_ENV=development python -m service_base.serve media
```
