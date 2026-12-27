# Changes

## Next

- `usage` has a last line with what is waiting to be swept.
- A recording no longer loses a piece that another recording, or the same one, had more than once and dropped once. The first
  command in a vault counts anew who needs what, so nothing more is lost there, and what stayed for no reason is swept after 14 days.

## 3.4.0, September 2026

- `copy` makes a second recording of one that is there, for a programme that is made from another.
- `compare` lists a piece as often as it went or came. It was there once, even if an editor had taken out four pips.

## 3.3.0, May 2026

- The new cutting room can `splice` and `cut`. Until now there was only `trim`.
- `take` on a recording that is there gives it a new version, for a better transfer of the same tape.

## 3.2.1, February 2026

- A chunk that is needed again before it's swept keeps its place. It was written once more.

## 3.2.0, November 2025

- `undo` brings back the version before the last edit.
- Format 3: chunks are in 256 folders, since the office's file server couldn't list 400,000 files.

## 3.1.0, June 2025

- `sweep` waits 14 days.
- Format 2: a recording has its versions.

## 3.0.0, March 2025

- The first version that stores chunks. Format 1.
