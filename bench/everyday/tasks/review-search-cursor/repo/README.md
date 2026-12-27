# catalog-search

Product search for Halvergate, which runs the web shops of three ship chandlers: `norrvik`, `port-selwyn` and
`dunmarrow`. They sell from one catalog. This repository has the search API, its client, the search page of the shops and
the jobs that read the catalog through the API.

Node 22.22 or later runs the TypeScript as it is, without a build and without packages from npm. The catalog is a SQLite
file that the back office replaces every hour. The API only reads it. For work on your own machine it is filled from
`data/`.

| Folder | What is in it |
| :-- | :-- |
| `packages/api/` | The HTTP API: `GET /v1/search`, `/v1/facets` and `/v1/products/{id}` |
| `packages/client/` | The client that our own code uses |
| `packages/storefront/` | The search page: its state, its address and its HTML |
| `packages/jobs/` | Programs that run by the clock |
| `data/` | A cut of the catalog, and which shop may sell what |

## Documents

- [docs/search-api.md](docs/search-api.md): what a call takes and gives. Partners build on this.
- [docs/cursors.md](docs/cursors.md): how paging by cursor works, and why
- [docs/client.md](docs/client.md): what the client promises
- [docs/storefront.md](docs/storefront.md): how the search page behaves
- [docs/operations.md](docs/operations.md): settings, the cache, the limits and the jobs

## Working on it

```
node packages/api/src/server.ts     # listens on port 8080
node --test                         # runs tests/
```
