# config/gantry.json

| Key | Default | What it is |
| :-- | --: | :-- |
| `box.address`, `box.port` | | Where the encoder box is. |
| `encoders.sessions` | 4 | What the licence allows. |
| `encoders.forLive` | 1 | How many of these the night's work must leave alone. |
| `encoders.patienceMs` | 20000 | How long a relay waits for an encoder before it gives up. |
| `encoders.idleMs` | 120000 | How long a session is kept that nobody uses. |
| `folders.recordings`, `folders.files` | | Where the studio puts its recordings, and where the files go. |
| `partners` | | For each partner: `address`, `port` and `format`. |

The four `encoders` values are handed to the pool as `sessions`, `forLive`, `patience` and `idle`. The stopgap takes them and does nothing
with them.
