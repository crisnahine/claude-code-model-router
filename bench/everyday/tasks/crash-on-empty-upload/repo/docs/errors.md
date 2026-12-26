# Codes

What the API answers when it doesn't do what it was asked. The status and the code don't change, since the portal and the scripts of the reading service depend on them. The text is for people and can change.

| Status | Code | When |
| :-- | :-- | :-- |
| 400 | `bad_query` | A parameter in the query has no sense |
| 401 | `not_signed_in` | No token, an unknown one, or one that ran out |
| 403 | `not_allowed` | The role doesn't include it |
| 404 | `unknown_path` | There is no such address |
| 404 | `unknown_site` | No site has this code |
| 404 | `unknown_document` | The site has no document with this number |
| 405 | `unknown_method` | The address is there, but not for this method |
| 409 | `site_closed` | An upload for a site that was closed |
| 413 | `too_large` | A file of more than 2 MB |
| 415 | `wrong_type` | A type of file that this address doesn't take |
| 422 | `not_utf8` | A table in another encoding |
| 422 | `empty_file` | A file with nothing in it |
| 422 | `wrong_header` | A table without one of the columns that it must have |
| 422 | `bad_row` | A row that can't be right. `line` has its number in the file |
| 500 | `internal` | A fault of ours. The server's log has the trace |

For uploads, [uploads.md](uploads.md) says in which order these are checked.
