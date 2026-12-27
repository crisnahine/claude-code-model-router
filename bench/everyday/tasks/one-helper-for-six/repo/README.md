# Cairn

Builds the site of Fellmark Walks: walks in the hills around Skarrowdale and further off, with photos, a few longer guides,
a feed and pages by tag. The data is in data/, and the result is a folder of plain files that we copy to the server.

Python 3.9 and the standard library, nothing else.

```bash
python3 -m cairn build out            # write the whole site into out/
python3 -m cairn walks --tag "Dog friendly"
python3 -m cairn check                # look for mistakes in data/
python3 tools/photo_check.py ~/Pictures/2026-05
python3 -m unittest discover -s tests -t .
```

| Page | What it holds |
| :-- | :-- |
| [data.md](docs/data.md) | The files in data/, the names of photos, and how long a walk takes |
| [slugs.md](docs/slugs.md) | How a title becomes a part of an address or a file name |
| [old-links.md](docs/old-links.md) | The addresses of the site before 2020, which still have to work |
| [guides.md](docs/guides.md) | How guides are written, and the links to their headings |
| [publishing.md](docs/publishing.md) | From a change in data/ to the server |
| [shared.md](docs/shared.md) | The helpers in cairn/shared/ |

[CONTRIBUTING.md](CONTRIBUTING.md) is for whoever changes the code.
