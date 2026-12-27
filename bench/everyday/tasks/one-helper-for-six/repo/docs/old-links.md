# Links of the old site

From 2013 to 2019 the site ran on a program that Per had written over a winter. It made the address of a walk from its title in
its own way, and those addresses are in the first two printed guides, on the signs at the car parks of Hollin Bank and Tarn Foot,
and in the bookmarks of half of Skarrowdale. So `build` writes `redirects.txt`, with a line for each walk that was on the site by
then, from the old address to the new one.

What the old program did, and `cairn/oldlinks.py` does to this day:

- All letters are small.
- Every character outside ASCII is dropped, with no other in its place. `Blåhø` was `blh`, not `blaho`.
- Everything else but letters and digits becomes a hyphen, one for several in a row. That goes for an apostrophe and `&` as well:
  `Miller's Dale` was `miller-s-dale`.
- A hyphen at the beginning goes. Then the result is cut to 50 characters. A hyphen at the end stays, as Per hadn't thought
  of it.
- The address ended in `.htm`, below `/walk/`.

It isn't pretty, and it can't be changed: the server compares the addresses letter by letter. A walk that was first
published in 2020 or later has no old address.
