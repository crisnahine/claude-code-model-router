# Changelog

All notable changes to this package are listed here, newest first.

## 4.17.9 (unreleased)

- The default buffer is now larger, which makes big inputs faster.
- Fixed a crash when the input held a byte order mark.

## 4.17.8 - 2026-01-25

- Fixed a crash when the input held a byte order mark.
- The package no longer prints to standard output when it is used as a library.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.17.7 - 2025-12-02

- Fixed a case where a path with spaces was split in two.
- The default buffer is now larger, which makes big inputs faster.

## 4.17.6 - 2025-11-10

- Cleaned up how temporary files are removed on exit.
- The package no longer prints to standard output when it is used as a library.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a hook that runs after each item is processed.

## 4.17.5 - 2025-10-15

- Fixed a typo in a log message that made it hard to search for.
- Added an option to keep going after the first error.
- Added a command line flag to print the version and exit.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.17.4 - 2025-09-23

- Documented the limits of the cache and what happens when it is full.
- Added a way to set the retry delay per call.
- Fixed a crash when the input held a byte order mark.
- Added a command line flag to print the version and exit.

## 4.17.3 - 2025-08-14

- Reading a file with a very long first line no longer uses a lot of memory.
- Tests now run in a random order to catch hidden dependencies between them.
- Fixed a crash when the input held a byte order mark.

## 4.17.2 - 2025-07-16

- Fixed a crash when the input held a byte order mark.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Error messages now say which field failed and why.

## 4.17.1 - 2025-06-20

- Sped up start-up by loading rarely used parts on demand.
- Tests now run in a random order to catch hidden dependencies between them.
- Added support for a newer runtime and dropped the oldest one we supported.

## 4.17.0 - 2025-05-25

- The package no longer prints to standard output when it is used as a library.
- Fixed a case where a path with spaces was split in two.

## 4.16.1 - 2025-04-17

- Sped up start-up by loading rarely used parts on demand.
- Fixed a typo in a log message that made it hard to search for.
- Added an option to keep going after the first error.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.16.0 - 2025-03-14

- Added a hook that runs after each item is processed.
- Sped up start-up by loading rarely used parts on demand.
- Added support for a newer runtime and dropped the oldest one we supported.
- Error messages now say which field failed and why.

## 4.15.2 - 2025-02-15

- Reading a file with a very long first line no longer uses a lot of memory.
- The default buffer is now larger, which makes big inputs faster.
- Fixed output that came out in the wrong order on some systems.
- The package no longer prints to standard output when it is used as a library.

## 4.15.1 - 2025-01-24

- Fixed a case where a path with spaces was split in two.
- Tests now run in a random order to catch hidden dependencies between them.
- Added an option to keep going after the first error.

## 4.15.0 - 2024-12-26

- Reading a file with a very long first line no longer uses a lot of memory.
- Added an option to keep going after the first error.
- Fixed a case where a path with spaces was split in two.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.14.6 - 2024-11-28

- Fixed a crash when the input held a byte order mark.
- Fixed output that came out in the wrong order on some systems.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- The package no longer prints to standard output when it is used as a library.

## 4.14.5 - 2024-10-12

- Fixed output that came out in the wrong order on some systems.
- The default buffer is now larger, which makes big inputs faster.
- Fixed a typo in a log message that made it hard to search for.
- Fixed a rare hang when two callers closed at once.

## 4.14.4 - 2024-09-15

- Added a hook that runs after each item is processed.
- Fixed a crash when the input held a byte order mark.
- Fixed a case where a path with spaces was split in two.

