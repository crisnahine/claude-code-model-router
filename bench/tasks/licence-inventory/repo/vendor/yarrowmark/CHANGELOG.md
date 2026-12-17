# Changelog

All notable changes to this package are listed here, newest first.

## 4.16.0 (unreleased)

- Added a hook that runs after each item is processed.
- The package no longer prints to standard output when it is used as a library.

## 4.15.5 - 2025-02-27

- The package no longer prints to standard output when it is used as a library.
- Sped up start-up by loading rarely used parts on demand.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 4.15.4 - 2025-01-21

- Cleaned up how temporary files are removed on exit.
- Reading a file with a very long first line no longer uses a lot of memory.

## 4.15.3 - 2024-12-25

- Added an option to keep going after the first error.
- Added a way to set the retry delay per call.
- Fixed a case where a path with spaces was split in two.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.15.2 - 2024-11-22

- Cleaned up how temporary files are removed on exit.
- Fixed a crash when the input held a byte order mark.

## 4.15.1 - 2024-10-11

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a command line flag to print the version and exit.
- The package no longer prints to standard output when it is used as a library.

## 4.15.0 - 2024-09-23

- Fixed output that came out in the wrong order on some systems.
- Added an option to keep going after the first error.

## 4.14.6 - 2024-08-06

- Fixed a case where a path with spaces was split in two.
- Added a way to set the retry delay per call.
- Added a command line flag to print the version and exit.
- Added an option to keep going after the first error.

## 4.14.5 - 2024-07-21

- Fixed a typo in a log message that made it hard to search for.
- Added a hook that runs after each item is processed.
- Added a command line flag to print the version and exit.

## 4.14.4 - 2024-06-09

- The package no longer prints to standard output when it is used as a library.
- Documented the limits of the cache and what happens when it is full.

## 4.14.3 - 2024-05-25

- Tests now run in a random order to catch hidden dependencies between them.
- Fixed a typo in a log message that made it hard to search for.

## 4.14.2 - 2024-04-28

- The default buffer is now larger, which makes big inputs faster.
- Cleaned up how temporary files are removed on exit.
- Documented the limits of the cache and what happens when it is full.
- Reading a file with a very long first line no longer uses a lot of memory.

## 4.14.1 - 2024-03-25

- Fixed a rare hang when two callers closed at once.
- Fixed output that came out in the wrong order on some systems.
- Sped up start-up by loading rarely used parts on demand.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.14.0 - 2024-02-09

- Fixed a case where a path with spaces was split in two.
- Added a hook that runs after each item is processed.

## 4.13.4 - 2024-01-06

- Added a hook that runs after each item is processed.
- Fixed a crash when the input held a byte order mark.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.13.3 - 2023-12-07

- The default buffer is now larger, which makes big inputs faster.
- Error messages now say which field failed and why.
- Fixed a crash when the input held a byte order mark.
- Fixed output that came out in the wrong order on some systems.

## 4.13.2 - 2023-11-25

- Added an option to keep going after the first error.
- Fixed output that came out in the wrong order on some systems.
- The default buffer is now larger, which makes big inputs faster.
- Reading a file with a very long first line no longer uses a lot of memory.

## 4.13.1 - 2023-10-26

- Error messages now say which field failed and why.
- Sped up start-up by loading rarely used parts on demand.
- Fixed a crash when the input held a byte order mark.
- Cleaned up how temporary files are removed on exit.

## 4.13.0 - 2023-09-19

- Fixed a crash when the input held a byte order mark.
- Added a way to set the retry delay per call.
- Added an option to keep going after the first error.
- The package no longer prints to standard output when it is used as a library.

## 4.12.0 - 2023-08-13

- Error messages now say which field failed and why.
- Fixed a case where a path with spaces was split in two.
- Cleaned up how temporary files are removed on exit.

