# The API

A user has a name, a role (`lab`, `lead` or `ward`) and, on a ward, the ward. A lead can do whatever `lab` can.

| Route | Who | What |
| :-- | :-- | :-- |
| `POST /samples` | `lab` | registers a sample, with `id`, `patient`, `ward` and `tests` |
| `POST /messages` | `lab` | takes messages of an analyser, one a line |
| `GET /worklist` | `lab` | the results that are `received` or `held`, the oldest first |
| `POST /results/<id>/release` | `lab` | releases a result |
| `POST /results/<id>/correct` | `lab` | corrects a result, with `value` |
| `GET /calls` | `lab` | the phone list |
| `GET /wards/<ward>/results` | `lab`, and `ward` for its own | what the ward can see |
| `GET /patients/<patient>/<test>` | `lab` | all results of a patient for one test, the newest first |
| `GET /figures/<day>` | `lab` | the daily figures, for a day such as `2026-12-07` |
| `GET /auto-release` | `lab` | whether automatic release is on, and how many samples are in the queue |
| `POST /auto-release` | `lead` | switches it, with `on`: true or false |

Whoever may not do something gets a 403, and somebody who isn't signed in a 401.
