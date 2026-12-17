# Changelog

All notable changes to this package are listed here, newest first.

## 3.7.0 (unreleased)

- Reading a file with a very long first line no longer uses a lot of memory.
- The default buffer is now larger, which makes big inputs faster.

## 3.6.5 - 2024-04-22

- Fixed a rare hang when two callers closed at once.
- Tests now run in a random order to catch hidden dependencies between them.
- The package no longer prints to standard output when it is used as a library.
- Sped up start-up by loading rarely used parts on demand.

## 3.6.4 - 2024-03-06

- Added support for a newer runtime and dropped the oldest one we supported.
- Added an option to keep going after the first error.

## 3.6.3 - 2024-02-15

- Documented the limits of the cache and what happens when it is full.
- Sped up start-up by loading rarely used parts on demand.
- Fixed a crash when the input held a byte order mark.

## 3.6.2 - 2024-01-14

- Added a way to set the retry delay per call.
- Added a command line flag to print the version and exit.
- Fixed a typo in a log message that made it hard to search for.

## 3.6.1 - 2023-12-06

- Documented the limits of the cache and what happens when it is full.
- Error messages now say which field failed and why.
- Fixed output that came out in the wrong order on some systems.
- The default buffer is now larger, which makes big inputs faster.

## 3.6.0 - 2023-11-09

- Fixed an off-by-one error when a window ended exactly on a boundary.
- The default buffer is now larger, which makes big inputs faster.

## 3.5.5 - 2023-10-28

- Fixed output that came out in the wrong order on some systems.
- Added a hook that runs after each item is processed.
- Cleaned up how temporary files are removed on exit.
- Added a way to set the retry delay per call.

## 3.5.4 - 2023-09-26

- Fixed output that came out in the wrong order on some systems.
- Fixed a typo in a log message that made it hard to search for.

## 3.5.3 - 2023-08-07

- The package no longer prints to standard output when it is used as a library.
- Added support for a newer runtime and dropped the oldest one we supported.
- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed a case where a path with spaces was split in two.

## 3.5.2 - 2023-07-06

- Fixed a rare hang when two callers closed at once.
- Added support for a newer runtime and dropped the oldest one we supported.
- Added a command line flag to print the version and exit.

## 3.5.1 - 2023-06-15

- Tests now run in a random order to catch hidden dependencies between them.
- Fixed output that came out in the wrong order on some systems.
- The default buffer is now larger, which makes big inputs faster.

## 3.5.0 - 2023-05-08

- Added a command line flag to print the version and exit.
- Added a way to set the retry delay per call.

## 3.4.3 - 2023-04-01

- Fixed a crash when the input held a byte order mark.
- Added a way to set the retry delay per call.
- Added an option to keep going after the first error.

## 3.4.2 - 2023-03-13

- The default buffer is now larger, which makes big inputs faster.
- Fixed a case where a path with spaces was split in two.
- Fixed a typo in a log message that made it hard to search for.
- Added a hook that runs after each item is processed.

## 3.4.1 - 2023-02-16

- Tests now run in a random order to catch hidden dependencies between them.
- Error messages now say which field failed and why.
- Added support for a newer runtime and dropped the oldest one we supported.

## 3.4.0 - 2023-01-08

- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed a rare hang when two callers closed at once.

## 3.3.4 - 2022-12-26

- Cleaned up how temporary files are removed on exit.
- Tests now run in a random order to catch hidden dependencies between them.

## 3.3.3 - 2022-11-11

- Sped up start-up by loading rarely used parts on demand.
- The package no longer prints to standard output when it is used as a library.

## 3.3.2 - 2022-10-11

- Fixed a case where a path with spaces was split in two.
- Error messages now say which field failed and why.
- The package no longer prints to standard output when it is used as a library.
- Added an option to keep going after the first error.

## 3.3.1 - 2022-09-26

- Fixed an off-by-one error when a window ended exactly on a boundary.
- The default buffer is now larger, which makes big inputs faster.

