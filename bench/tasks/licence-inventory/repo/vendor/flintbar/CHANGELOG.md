# Changelog

All notable changes to this package are listed here, newest first.

## 2.7.0 (unreleased)

- Fixed a case where a path with spaces was split in two.
- Added a command line flag to print the version and exit.

## 2.6.3 - 2025-12-17

- Fixed a case where a path with spaces was split in two.
- Fixed a crash when the input held a byte order mark.

## 2.6.2 - 2025-11-09

- Fixed a case where a path with spaces was split in two.
- Added a hook that runs after each item is processed.

## 2.6.1 - 2025-10-14

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a crash when the input held a byte order mark.
- Added a way to set the retry delay per call.

## 2.6.0 - 2025-09-11

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed output that came out in the wrong order on some systems.
- Added a hook that runs after each item is processed.

## 2.5.6 - 2025-08-24

- Added a hook that runs after each item is processed.
- Sped up start-up by loading rarely used parts on demand.

## 2.5.5 - 2025-07-28

- The package no longer prints to standard output when it is used as a library.
- Fixed a rare hang when two callers closed at once.
- Sped up start-up by loading rarely used parts on demand.
- Cleaned up how temporary files are removed on exit.

## 2.5.4 - 2025-06-06

- Added a hook that runs after each item is processed.
- Added a command line flag to print the version and exit.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.5.3 - 2025-05-09

- Added a hook that runs after each item is processed.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 2.5.2 - 2025-04-01

- Added a way to set the retry delay per call.
- The package no longer prints to standard output when it is used as a library.
- Fixed a case where a path with spaces was split in two.

## 2.5.1 - 2025-03-26

- Fixed a crash when the input held a byte order mark.
- Added a hook that runs after each item is processed.
- Fixed a rare hang when two callers closed at once.

## 2.5.0 - 2025-02-13

- Added a way to set the retry delay per call.
- Fixed a case where a path with spaces was split in two.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.4.1 - 2025-01-25

- Documented the limits of the cache and what happens when it is full.
- Added support for a newer runtime and dropped the oldest one we supported.
- Reading a file with a very long first line no longer uses a lot of memory.
- The package no longer prints to standard output when it is used as a library.

## 2.4.0 - 2024-12-07

- Cleaned up how temporary files are removed on exit.
- The default buffer is now larger, which makes big inputs faster.
- The package no longer prints to standard output when it is used as a library.

## 2.3.4 - 2024-11-07

- Documented the limits of the cache and what happens when it is full.
- Fixed output that came out in the wrong order on some systems.
- Fixed a case where a path with spaces was split in two.
- Error messages now say which field failed and why.

## 2.3.3 - 2024-10-02

- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed a crash when the input held a byte order mark.

## 2.3.2 - 2024-09-27

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a case where a path with spaces was split in two.
- The package no longer prints to standard output when it is used as a library.
- Added a way to set the retry delay per call.

## 2.3.1 - 2024-08-16

- Fixed a typo in a log message that made it hard to search for.
- Fixed a crash when the input held a byte order mark.

## 2.3.0 - 2024-07-20

- Reading a file with a very long first line no longer uses a lot of memory.
- Added an option to keep going after the first error.
- Added a hook that runs after each item is processed.

## 2.2.3 - 2024-06-24

- Fixed a typo in a log message that made it hard to search for.
- Fixed a crash when the input held a byte order mark.
- Documented the limits of the cache and what happens when it is full.

## 2.2.2 - 2024-05-12

- Added a way to set the retry delay per call.
- Fixed output that came out in the wrong order on some systems.
- Sped up start-up by loading rarely used parts on demand.
- Fixed a case where a path with spaces was split in two.

