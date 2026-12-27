# The search page

The page shows the products it has and a button "Show more" while there are more. The button adds the next products below.

- **A new search starts at the top.** When the words, a filter or the order change, the old products go away and the first
  page of the new search is fetched.
- The address of the page has the words, the filters and the order, not how far somebody scrolled. A link that is shared
  or opened again shows the first products. Old links can have a `page` in them, and it is ignored.
- Answers can come in another order than the questions. An answer to an earlier question is thrown away.
- "Show more" can give nothing new, when all products of a page may not be shown in this shop. The page then fetches the
  next one by itself, until something comes or the list ends.
- If the cursor has expired, because the page was open since yesterday, the search starts again from the top. No error is
  shown for that. For any other error the page shows a message and a button to try again.
- A product without a price says "Price on request".
