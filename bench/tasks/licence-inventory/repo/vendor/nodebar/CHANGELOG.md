# Changelog

All notable changes to this package are listed here, newest first.

## 2.16.5 (unreleased)

- Cleaned up how temporary files are removed on exit.
- Fixed output that came out in the wrong order on some systems.

## 2.16.4 - 2025-09-12

- Fixed an off-by-one error when a window ended exactly on a boundary.
- The default buffer is now larger, which makes big inputs faster.
- Documented the limits of the cache and what happens when it is full.

## 2.16.3 - 2025-08-28

- The package no longer prints to standard output when it is used as a library.
- Added a command line flag to print the version and exit.
- Fixed a crash when the input held a byte order mark.
- Fixed output that came out in the wrong order on some systems.

## 2.16.2 - 2025-07-19

- Tests now run in a random order to catch hidden dependencies between them.
- Cleaned up how temporary files are removed on exit.
- Added a command line flag to print the version and exit.

## 2.16.1 - 2025-06-18

- Fixed output that came out in the wrong order on some systems.
- Sped up start-up by loading rarely used parts on demand.
- Added a command line flag to print the version and exit.

## 2.16.0 - 2025-05-21

- Sped up start-up by loading rarely used parts on demand.
- Added support for a newer runtime and dropped the oldest one we supported.
- The default buffer is now larger, which makes big inputs faster.
- Added a hook that runs after each item is processed.

## 2.15.3 - 2025-04-14

- The package no longer prints to standard output when it is used as a library.
- Added a hook that runs after each item is processed.
- Added support for a newer runtime and dropped the oldest one we supported.
- Sped up start-up by loading rarely used parts on demand.

## 2.15.2 - 2025-03-28

- Fixed a rare hang when two callers closed at once.
- The default buffer is now larger, which makes big inputs faster.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 2.15.1 - 2025-02-05

- Added an option to keep going after the first error.
- The package no longer prints to standard output when it is used as a library.
- Added a hook that runs after each item is processed.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 2.15.0 - 2025-01-24

- Documented the limits of the cache and what happens when it is full.
- Error messages now say which field failed and why.
- Reading a file with a very long first line no longer uses a lot of memory.

## 2.14.3 - 2024-12-19

- Fixed output that came out in the wrong order on some systems.
- Cleaned up how temporary files are removed on exit.

## 2.14.2 - 2024-11-12

- Added an option to keep going after the first error.
- Fixed a crash when the input held a byte order mark.
- Error messages now say which field failed and why.
- The package no longer prints to standard output when it is used as a library.

## 2.14.1 - 2024-10-11

- Fixed a typo in a log message that made it hard to search for.
- Added a command line flag to print the version and exit.
- Fixed a case where a path with spaces was split in two.

## 2.14.0 - 2024-09-04

- Added support for a newer runtime and dropped the oldest one we supported.
- Added an option to keep going after the first error.
- Documented the limits of the cache and what happens when it is full.
- The default buffer is now larger, which makes big inputs faster.

## 2.13.4 - 2024-08-05

- Fixed a typo in a log message that made it hard to search for.
- Added a hook that runs after each item is processed.

## 2.13.3 - 2024-07-28

- Reading a file with a very long first line no longer uses a lot of memory.
- The package no longer prints to standard output when it is used as a library.

## 2.13.2 - 2024-06-03

- Sped up start-up by loading rarely used parts on demand.
- The default buffer is now larger, which makes big inputs faster.

## 2.13.1 - 2024-05-10

- Reading a file with a very long first line no longer uses a lot of memory.
- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a crash when the input held a byte order mark.
- Fixed a typo in a log message that made it hard to search for.

## 2.13.0 - 2024-04-18

- Fixed output that came out in the wrong order on some systems.
- Cleaned up how temporary files are removed on exit.
- Fixed a case where a path with spaces was split in two.
- The package no longer prints to standard output when it is used as a library.

