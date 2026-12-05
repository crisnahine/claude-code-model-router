# notifications

Owned by team-platform. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /messages`: `CreateMessageHandler` in `handlers/create_message.py`
- `POST /messages/export`: `ExportMessagesHandler` in `handlers/export_messages.py`
- `POST /preferences/export`: `ExportPreferencesHandler` in `handlers/export_preferences.py`
- `GET /preferences/{id}`: `GetPreferenceHandler` in `handlers/get_preference.py`
- `GET /messages`: `ListMessagesHandler` in `handlers/list_messages.py`

## Calls out to

- `mail_relay`
- `sms_gateway`
- `accounts`
- `documents`

## Running it

```
APP_ENV=development python -m service_base.serve notifications
```
