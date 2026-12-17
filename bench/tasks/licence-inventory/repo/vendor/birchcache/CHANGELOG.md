# Changelog

All notable changes to this package are listed here, newest first.

## 3.17.0 (unreleased)

- Added a hook that runs after each item is processed.
- Tests now run in a random order to catch hidden dependencies between them.

## 3.16.4 - 2025-03-18

- Fixed a rare hang when two callers closed at once.
- Cleaned up how temporary files are removed on exit.
- Documented the limits of the cache and what happens when it is full.

## 3.16.3 - 2025-02-07

- Added a command line flag to print the version and exit.
- Added an option to keep going after the first error.
- Added support for a newer runtime and dropped the oldest one we supported.

## 3.16.2 - 2025-01-16

- Reading a file with a very long first line no longer uses a lot of memory.
- Cleaned up how temporary files are removed on exit.

## 3.16.1 - 2024-12-14

- The package no longer prints to standard output when it is used as a library.
- The default buffer is now larger, which makes big inputs faster.

## 3.16.0 - 2024-11-26

- Added a command line flag to print the version and exit.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 3.15.5 - 2024-10-08

- Added an option to keep going after the first error.
- Fixed a typo in a log message that made it hard to search for.

## 3.15.4 - 2024-09-28

- Added a hook that runs after each item is processed.
- The default buffer is now larger, which makes big inputs faster.
- Sped up start-up by loading rarely used parts on demand.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 3.15.3 - 2024-08-17

- Added a command line flag to print the version and exit.
- Cleaned up how temporary files are removed on exit.
- The default buffer is now larger, which makes big inputs faster.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 3.15.2 - 2024-07-12

- Fixed output that came out in the wrong order on some systems.
- The default buffer is now larger, which makes big inputs faster.
- Fixed a typo in a log message that made it hard to search for.
- Reading a file with a very long first line no longer uses a lot of memory.

## 3.15.1 - 2024-06-20

- Added an option to keep going after the first error.
- Tests now run in a random order to catch hidden dependencies between them.
- Fixed a rare hang when two callers closed at once.

## 3.15.0 - 2024-05-04

- Added an option to keep going after the first error.
- Added a hook that runs after each item is processed.

## 3.14.4 - 2024-04-25

- Fixed a case where a path with spaces was split in two.
- Added support for a newer runtime and dropped the oldest one we supported.
- Added a command line flag to print the version and exit.

## 3.14.3 - 2024-03-23

- Added support for a newer runtime and dropped the oldest one we supported.
- Added a command line flag to print the version and exit.

## 3.14.2 - 2024-02-28

- Tests now run in a random order to catch hidden dependencies between them.
- The package no longer prints to standard output when it is used as a library.
- Fixed a rare hang when two callers closed at once.
- The default buffer is now larger, which makes big inputs faster.

## 3.14.1 - 2024-01-16

- Fixed a case where a path with spaces was split in two.
- Cleaned up how temporary files are removed on exit.
- The package no longer prints to standard output when it is used as a library.
- Sped up start-up by loading rarely used parts on demand.

## 3.14.0 - 2023-12-08

- Fixed a rare hang when two callers closed at once.
- Sped up start-up by loading rarely used parts on demand.

## 3.13.2 - 2023-11-25

- Fixed a case where a path with spaces was split in two.
- Cleaned up how temporary files are removed on exit.
- The default buffer is now larger, which makes big inputs faster.
- Error messages now say which field failed and why.

## 3.13.1 - 2023-10-21

- Cleaned up how temporary files are removed on exit.
- The default buffer is now larger, which makes big inputs faster.
- Fixed a case where a path with spaces was split in two.

## 3.13.0 - 2023-09-04

- Added support for a newer runtime and dropped the oldest one we supported.
- Added an option to keep going after the first error.
- Sped up start-up by loading rarely used parts on demand.
- Documented the limits of the cache and what happens when it is full.

