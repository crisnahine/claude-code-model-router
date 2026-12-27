# The format of deploy.json

One file for each service, in `services/<name>/deploy.json`. The deploy tool reads the copy on `main`.

| Key | What it is |
| :-- | :-- |
| `service` | The folder's name |
| `policy` | The revision of the policy that the file follows, as `YYYY-MM` |
| `runtime` | The version of the language that the image is built on, as a string |
| `image` | The image, without its tag |
| `environments` | `staging` and `production` |
| `rollout` | How a new version replaces the old one |
| `env`, `secrets` | What the containers get. A secret is a name in the vault, never its value. |

An environment has these keys:

| Key | What it is |
| :-- | :-- |
| `url` | Where it answers |
| `replicas` | How many containers run |
| `deployers` | Who may start a deployment by hand: `team:<team>`, `oncall:<team>`, `group:<group>` or `user:<name>`. The order means nothing. |
| `auto` | Whether each change that is merged is deployed by itself |
| `approvals` | Production alone: how many people must approve a deployment, besides the one who starts it |
| `window` | Production alone: the `days`, and the times `from` and `to` between which a deployment may start, in local time |

`rollout` has a `strategy` (`rolling` or `canary`), a `timeout_minutes` after which the deployment counts as failed and is
rolled back, and the `health` path that is asked. A canary also has its `steps`, in percent.

The teams and who is in them are in `teams.json`. `oncall:<team>` is whoever is on call for the team at that moment.
