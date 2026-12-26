# API

The portal and the night import use it. Every answer but a document and a statement is JSON in UTF-8.

## Signing in

Each request carries `Authorization: Bearer <token>`. Tokens are made in the office, belong to one person and run out on a day.

| Role | Look | Upload | Bills |
| :-- | :-- | :-- | :-- |
| `reader` | yes | no | no |
| `clerk` | yes | yes | no |
| `manager` | yes | yes | yes |

## Looking

| Address | Answer |
| :-- | :-- |
| `GET /sites` | `sites`: every site, closed ones too |
| `GET /sites/{site}/tenants` | `tenants`: who has the units now |
| `GET /sites/{site}/readings?month=2026-11` | `readings` of the month, and `missing`: the meters without one |
| `GET /sites/{site}/tariffs` | `tariffs`, the newest first |
| `GET /sites/{site}/imports?limit=50` | `imports`: the import log, the newest first |
| `GET /sites/{site}/documents` | `documents`: names, types and sizes, the newest first |
| `GET /sites/{site}/documents/{id}` | The document itself |
| `GET /sites/{site}/bills?month=2026-11` | `bills`: the total for each unit |
| `GET /sites/{site}/bills/{unit}?month=2026-11` | The statement as text |

Without `month`, it is the month before the current one. Amounts are strings with a point, such as `"0.2931"`, since a float can't hold them.

## Uploading

`POST /sites/{site}/{kind}`, where `kind` is `readings`, `tenants`, `tariffs` or `documents`. The body is the file itself, not a form, and `Content-Type` says what it is. With `?check=1` everything is checked and answered as usual and nothing is kept, neither the data nor an entry in the import log. [uploads.md](uploads.md) has the rest.

## Answers that aren't 200

`{"error": code, "message": text, "line": number or null}`. The codes are in [errors.md](errors.md). The portal shows `message` as it is and jumps to `line` in its preview of the file.
