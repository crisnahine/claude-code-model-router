# The format of ci.json

One file for each service, in `services/<name>/ci.json`. The runner reads it on each push. `tools/validate.py` checks the
form of the file, not whether it follows [the policy](policy.md).

| Key | What it is |
| :-- | :-- |
| `service` | The folder's name |
| `policy` | The revision of the policy that the file follows, as `YYYY-MM` |
| `matrix` | An object with one key, the language, and the versions to test as a list of strings |
| `triggers` | When the pipeline runs: `pull_request`, `push` (branches), `paths`, and `nightly` (a time in UTC, or `null`) |
| `env` | Environment variables for all jobs |
| `jobs` | An object with a job under each name |
| `required_checks` | The names of the jobs that must pass before a merge. The order means nothing. |
| `cache` | Folders that are kept from run to run |
| `notify` | The channel that hears of a failure on `main` |

A job has these keys:

| Key | What it is |
| :-- | :-- |
| `runner` | The image to run on. `-large` has 8 processors, the others have 2. |
| `timeout_minutes` | A whole number. The job is ended after that. Without it, the runner's own limit of six hours holds. |
| `needs` | The jobs that must have passed before this one starts. Leave it out if there are none. |
| `matrix` | `true` runs the job once for each version of the file's `matrix` |
| `runtime` | The one version that the job runs on, as a string. A job has either this or `matrix`, or neither if it only calls tools. |
| `services` | Containers that run beside the job |
| `env` | Environment variables for this job |
| `steps` | What to do, in order. Each step has a `name` and a `run`. |

Versions are strings, since the number `3.10` is the same as `3.1`.

`tools/plan.py <name>` prints the jobs of a service in the order in which they start, with the longest time that a run can
take.
