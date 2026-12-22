# Changelog

All notable changes to this package are listed here, newest first.

## 1.9.0 (unreleased)

- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed a rare hang when two callers closed at once.

## 1.8.6 - 2026-07-05

- Fixed a crash when the input held a byte order mark.
- Documented the limits of the cache and what happens when it is full.
- Cleaned up how temporary files are removed on exit.
- Reading a file with a very long first line no longer uses a lot of memory.

## 1.8.5 - 2026-06-14

- Added a way to set the retry delay per call.
- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed a rare hang when two callers closed at once.

## 1.8.4 - 2026-05-08

- Fixed a rare hang when two callers closed at once.
- Added an option to keep going after the first error.
- Added a way to set the retry delay per call.
- Reading a file with a very long first line no longer uses a lot of memory.

## 1.8.3 - 2026-04-09

- Fixed output that came out in the wrong order on some systems.
- Added an option to keep going after the first error.
- Fixed a rare hang when two callers closed at once.
- Added a hook that runs after each item is processed.

## 1.8.2 - 2026-03-04

- Fixed output that came out in the wrong order on some systems.
- Fixed a crash when the input held a byte order mark.
- Fixed a rare hang when two callers closed at once.
- Reading a file with a very long first line no longer uses a lot of memory.

## 1.8.1 - 2026-02-22

- Cleaned up how temporary files are removed on exit.
- Added a command line flag to print the version and exit.
- Fixed a typo in a log message that made it hard to search for.
- Added a way to set the retry delay per call.

## 1.8.0 - 2026-01-27

- Sped up start-up by loading rarely used parts on demand.
- Fixed a crash when the input held a byte order mark.

## 1.7.0 - 2025-12-10

- Documented the limits of the cache and what happens when it is full.
- Added a hook that runs after each item is processed.
- Added support for a newer runtime and dropped the oldest one we supported.
- Added a way to set the retry delay per call.

## 1.6.5 - 2025-11-03

- Reading a file with a very long first line no longer uses a lot of memory.
- Documented the limits of the cache and what happens when it is full.

## 1.6.4 - 2025-10-18

- Reading a file with a very long first line no longer uses a lot of memory.
- The default buffer is now larger, which makes big inputs faster.
- Fixed a rare hang when two callers closed at once.

## 1.6.3 - 2025-09-07

- Fixed a rare hang when two callers closed at once.
- Sped up start-up by loading rarely used parts on demand.
- Error messages now say which field failed and why.
- Added an option to keep going after the first error.

## 1.6.2 - 2025-08-13

- Fixed a crash when the input held a byte order mark.
- Fixed a rare hang when two callers closed at once.

## 1.6.1 - 2025-07-15

- Fixed a rare hang when two callers closed at once.
- Cleaned up how temporary files are removed on exit.
- Documented the limits of the cache and what happens when it is full.
- The default buffer is now larger, which makes big inputs faster.

## 1.6.0 - 2025-06-24

- Error messages now say which field failed and why.
- Fixed a rare hang when two callers closed at once.

## 1.5.3 - 2025-05-09

- Added a way to set the retry delay per call.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Tests now run in a random order to catch hidden dependencies between them.

## 1.5.2 - 2025-04-20

- Fixed output that came out in the wrong order on some systems.
- Fixed a typo in a log message that made it hard to search for.
- Fixed a rare hang when two callers closed at once.

## 1.5.1 - 2025-03-17

- Added a way to set the retry delay per call.
- The package no longer prints to standard output when it is used as a library.
- Fixed a typo in a log message that made it hard to search for.

## 1.5.0 - 2025-02-12

- Added an option to keep going after the first error.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Cleaned up how temporary files are removed on exit.

## 1.4.2 - 2025-01-02

- Added a way to set the retry delay per call.
- Fixed output that came out in the wrong order on some systems.
- Fixed a typo in a log message that made it hard to search for.
- Added a command line flag to print the version and exit.

