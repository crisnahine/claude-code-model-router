# The book

The book is one JSON file.

```json
{
  "version": 1,
  "meters": [
    {
      "meter": 20418833,
      "gateway": "RB-0093",
      "replaces": null,
      "readings": [
        { "at": "2026-11-02T00:00:00Z", "wh": 18236900 },
        { "at": "2026-11-03T00:00:00Z", "wh": 18250114, "note": "read by hand" }
      ]
    }
  ]
}
```

- `meters` has one object for each meter, from the lowest number to the highest.
- `meter` and `replaces` are JSON numbers, with every digit of the number on the plate. `replaces` is `null` for a meter that
  took nobody's place.
- `gateway` is the gateway that sent the meter's last reading.
- `readings` go from the oldest to the newest. A meter has one reading for a moment: if a second one comes for the same moment,
  the later import wins. `note` is only there if the reading has one.

## Who else reads it

The billing office's program opens the book every morning. It is written in Java, reads `meter` and `replaces` as whole
numbers of 64 bits, and stops at anything else. We can't change that program, so the form of the book stays as it is.
How the file is spaced doesn't matter to it.
