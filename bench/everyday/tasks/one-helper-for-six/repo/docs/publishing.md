# Publishing

1. Change data/ and run `python3 -m cairn check`. It finds walks without a region, two walks with one address, photos of walks that
   don't exist, and links in guides that lead nowhere.
2. `python3 -m cairn build out` and look at the pages you have changed.
3. Send the change to one of the others. Two pairs of eyes, also for a comma.
4. Whoever takes it in copies `out/` to the server with the script on the server. Files that are the same aren't sent again, so
   addresses and file names must not change without need: a photo with a new name is a new upload of some megabytes, and the old
   one stays behind for ever.

The feed is read by about 900 people. An entry whose id changes turns up as new in all of their readers. That happened
in May 2022 with 31 walks at once, and we got mail.

`redirects.txt` is read by the server when it starts. After a change to it, somebody has to restart it.
