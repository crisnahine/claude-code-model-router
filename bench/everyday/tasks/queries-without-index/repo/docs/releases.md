# Releases

We release on Tuesday and Thursday, before the desks open at 07:00.

1. The release manager of the week merges what is ready by 16:00 the day before and tags it `YYYY.MM.DD`.
2. Staging gets the tag at once. It runs last night's copy of production with the names scrambled.
3. The nightly run goes over staging. In the morning, compare its summary with production's. Counts within a few percent
   are fine. Another order of magnitude is not.
4. Migrations run first, and the old version of the application has to keep working with them. That is why a column is
   renamed only when nothing old reads it any more, and why most renames take two releases.
5. The application follows, one host at a time.

## Going back

The application goes back to the last tag, which goes out like any other. The database doesn't go back: write a migration
that repairs what the last one did.

## Freeze

No releases from the last working day of a month up to and including the third of the next, while billing closes the
month. A fix for something that stops the desks from working can go out with a yes from both leads.

## Who to tell

| Change | Tell |
| :-- | :-- |
| Anything a desk sees | The desk leads, with a picture, two days ahead |
| Prices or bands | Commercial, who check ten bookings by hand on staging |
| Mail or text messages | Customer care |
| The nightly run | Whoever is on call that night |
