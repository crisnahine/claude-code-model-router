# The vaults that we have

| Vault | Where | Recordings | What for |
| :-- | :-- | --: | :-- |
| `/srv/vault/archive` | file server, basement | 31,000 | The digitised tapes, and every programme a week after it was on air. |
| `/srv/vault/news` | newsroom | 2,400 | Interviews and items. Most are withdrawn after a year. |
| `/srv/vault/cutting` | cutting room | 600 | Programmes that are being made. Heavily edited. |

At night, `strongroom-night` on the file server runs these for each vault, one after the other:

1. `sweep`
2. `check`, and it writes to archive@ if that ends with 1
3. the backup, which copies the files that are new and removes those that are gone

Before a new version of Strongroom is installed, we run it for a week with copies of the vaults for news and cutting. The big one
gets it on a Sunday.
