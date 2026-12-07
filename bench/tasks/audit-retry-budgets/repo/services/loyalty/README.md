# loyalty

Owned by team-growth. Settings are in `service.yaml`, with one file per environment in `config/` laid over it.

## Routes

- `POST /members/export`: `ExportMembersHandler` in `handlers/export_members.py`
- `POST /rewards/export`: `ExportRewardsHandler` in `handlers/export_rewards.py`
- `GET /rewards`: `ListRewardsHandler` in `handlers/list_rewards.py`
- `POST /members/{id}/sync`: `SyncMemberHandler` in `handlers/sync_member.py`
- `POST /rewards/{id}/sync`: `SyncRewardHandler` in `handlers/sync_reward.py`
- `PATCH /rewards/{id}`: `UpdateRewardHandler` in `handlers/update_reward.py`

## Calls out to

- `accounts`
- `orders`
- `notifications`
- `ledger`

## Running it

```
APP_ENV=development python -m service_base.serve loyalty
```
