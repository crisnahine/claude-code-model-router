# documents

Files that belong to a tenant. The table has what we know about a file, and the bucket has the file.

| Method | For whom |
| :-- | :-- |
| `upload(caller, tenant_id, file_name, data)` | The tenant, or `documents.manage`. The document's id |
| `documents(caller, tenant_id)` | The same |
| `download(caller, document_id)` | The same. (file name, content) |
| `share(caller, document_id, days=7)` | The same. A link's token |
| `open_link(token, request_id)` | Whoever has the link. (file name, content) |
| `hold(caller, document_id, on)` | `documents.manage` |
| `delete(caller, document_id)` | `documents.manage` |
| `purge(caller, days)` | `documents.manage`: the nightly run. How many |

- File names are kept as people typed them: "Letter to Dr Okonjo about mum.pdf".
- Links are for the council and for lawyers, who have no account. They work for up to 30 days and as often as someone opens them. They go with the document.
- A file in the bucket that no row points to does no harm. A monthly job of the platform team clears them out.
