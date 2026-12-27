# The files in data/

## walks.json

A list of walks. Each has:

| Field | What it holds |
| :-- | :-- |
| `number` | Given once and never again |
| `title` | Any text. The address comes from it, so think twice before you change one |
| `region` | One of the regions in `cairn/load.py` |
| `km`, `ascent` | Length in kilometres, metres of climbing |
| `grade` | `easy`, `moderate` or `hard` |
| `start` | `place`, and `lat` and `lon` in degrees |
| `tags` | Any number, as people read them: "Dog friendly" |
| `published`, `changed` | Days |
| `text` | Paragraphs, with an empty line between them |

When a title has to change after all, the address changes with it. Write to Hanne first. She keeps the list of what is
printed where.

## photos.csv

One line for a photo: `walk`, `number` (counts up within a walk), `caption`, `by`, `taken`. The pictures themselves aren't in here but
on the server.

A photo is called after its walk, its caption and its number: `14-the-ford-after-rain-2.jpg` is the second photo of walk 14. The caption
is made into a slug ([slugs.md](slugs.md)). The name is what search engines and people who save the picture see, so write captions
that say what is there: "The ford after rain", not "IMG 2231".

Each is on the server twice: 1600 pixels wide in `photos/`, 480 pixels in `photos/small/`, under the same name.

`tools/photo_check.py` looks through a folder of new pictures before they go up. It lists the photos of data/photos.csv that aren't
there, and it says what a picture should be called that somebody has named by hand. Pictures straight from a camera (`IMG_...`,
`DSC...`) are passed over.

We ask everybody who is in a picture, and we don't show number plates or the insides of farmyards.

## guides/

One file for a guide ([guides.md](guides.md)).

## What we work out from it

The time that a walk takes is worked out and not taken from whoever walked it, since Per is faster than any reader.

- 15 minutes for each kilometre, which is 4 km an hour.
- 10 minutes for every 100 metres of climbing.
- A `hard` walk takes a fifth longer, for the ground.
- The result is rounded to 10 minutes, a half upwards. Rests aren't in it, and the page says so.

So 12 km with 450 m of climbing take 225 minutes, shown as 3 h 50 min.

Walks near each other are shown at the foot of a page: up to three whose start is within 15 km as the crow flies, the
nearest first.
