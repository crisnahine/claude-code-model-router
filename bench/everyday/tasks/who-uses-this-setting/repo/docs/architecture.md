# The way of a photo

```
web shop -> gateway -> intake ----> store + queue "proofs" -> proofs -> shop shows the proof -> order
mail     -> mailroom ------^                                                              |
partners -> gateway -> partners ---^                                      queue "press" <-+-> queue "albums"
                                                                              press            albums
```

The **store** is a folder on a large disk, with one folder for each customer. A photo is written once and never changed. The
**queues** are folders too: a message is a small JSON file, and a worker takes the oldest one.

## Services

| Name | What it is for |
| :-- | :-- |
| gateway | nginx. TLS, static files, and the first look at each request. |
| storefront | The pages of the web shop. |
| intake | Takes the photos that customers upload. |
| partners | Takes the photos that travel agencies, schools and clubs send for their customers. |
| mailroom | Empties the mailbox to which customers can send photos. |
| proofs | Makes the small pictures that the shop shows. |
| albums | Lays out photo books. |
| press | Hands the orders to the printing machines. |
| accounts | Names, addresses, the picture of a profile. |

## Jobs

| Name | What it is for |
| :-- | :-- |
| contact-sheets | One page with all new photos of a school, for the photographer. |
| partner-export | A tar archive of the day for each partner, in parts. |
| sweep-uploads | Deletes photos that nobody ordered. |
| backup | A copy of the store on the second site. |
| usage-report | Numbers for the Monday meeting. |
| reprint-reminders | Tells customers that their photos will be deleted soon. |

The production host runs the jobs itself, outside the containers, with `deploy/production.env` as their environment.
