# The client

`packages/client` is for our own code. Partners have their own.

```ts
const client = new CatalogClient({ baseUrl: "https://search.halvergate.example", shop: "norrvik" });
const page = await client.search({ q: "dock line", sort: "price" });
for await (const product of searchAll(client, { category: "rope" })) { ... }
```

- `client.search` asks for one page. Pass the `next` of the last answer as `cursor`.
- `searchAll` gives every product that matches, once, however many pages that takes. If the cursor expires on the way
  (`cursor_expired`), it starts again and leaves out what it already gave. After three new starts it gives up with that
  error.
- An answer other than 200 is thrown as an `ApiError` with the `status` and the `code`.
- After a 429 or a 503 the client waits as long as `Retry-After` says, one second if it says nothing, and sends the same
  request again. It tries five times in all.
