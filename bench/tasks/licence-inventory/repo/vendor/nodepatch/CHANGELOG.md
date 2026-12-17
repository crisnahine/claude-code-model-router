# Changelog

All notable changes to this package are listed here, newest first.

## 1.13.0 (unreleased)

- Reading a file with a very long first line no longer uses a lot of memory.
- Error messages now say which field failed and why.

## 1.12.1 - 2023-07-28

- Cleaned up how temporary files are removed on exit.
- Reading a file with a very long first line no longer uses a lot of memory.
- Tests now run in a random order to catch hidden dependencies between them.
- Added a way to set the retry delay per call.

## 1.12.0 - 2023-06-14

- Sped up start-up by loading rarely used parts on demand.
- Fixed a typo in a log message that made it hard to search for.
- Cleaned up how temporary files are removed on exit.

## 1.11.5 - 2023-05-20

- Added a way to set the retry delay per call.
- Fixed a case where a path with spaces was split in two.

## 1.11.4 - 2023-04-19

- The package no longer prints to standard output when it is used as a library.
- Sped up start-up by loading rarely used parts on demand.

## 1.11.3 - 2023-03-14

- Added a command line flag to print the version and exit.
- Added a hook that runs after each item is processed.
- Error messages now say which field failed and why.
- Tests now run in a random order to catch hidden dependencies between them.

## 1.11.2 - 2023-02-04

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a crash when the input held a byte order mark.
- Added a hook that runs after each item is processed.
- Cleaned up how temporary files are removed on exit.

## 1.11.1 - 2023-01-05

- Added a way to set the retry delay per call.
- Fixed a typo in a log message that made it hard to search for.

## 1.11.0 - 2022-12-19

- The default buffer is now larger, which makes big inputs faster.
- Tests now run in a random order to catch hidden dependencies between them.
- Fixed a rare hang when two callers closed at once.

## 1.10.5 - 2022-11-03

- Added an option to keep going after the first error.
- Reading a file with a very long first line no longer uses a lot of memory.
- The default buffer is now larger, which makes big inputs faster.

## 1.10.4 - 2022-10-15

- The package no longer prints to standard output when it is used as a library.
- Sped up start-up by loading rarely used parts on demand.
- Added an option to keep going after the first error.

## 1.10.3 - 2022-09-14

- Fixed a rare hang when two callers closed at once.
- The package no longer prints to standard output when it is used as a library.
- Added a hook that runs after each item is processed.

## 1.10.2 - 2022-08-11

- The default buffer is now larger, which makes big inputs faster.
- Added an option to keep going after the first error.

## 1.10.1 - 2022-07-12

- Sped up start-up by loading rarely used parts on demand.
- Documented the limits of the cache and what happens when it is full.
- Fixed output that came out in the wrong order on some systems.

## 1.10.0 - 2022-06-04

- Fixed a crash when the input held a byte order mark.
- The default buffer is now larger, which makes big inputs faster.
- Added an option to keep going after the first error.
- Cleaned up how temporary files are removed on exit.

## 1.9.6 - 2022-05-12

- Cleaned up how temporary files are removed on exit.
- Added support for a newer runtime and dropped the oldest one we supported.
- Added a command line flag to print the version and exit.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 1.9.5 - 2022-04-06

- Fixed a crash when the input held a byte order mark.
- Cleaned up how temporary files are removed on exit.
- Documented the limits of the cache and what happens when it is full.
- Tests now run in a random order to catch hidden dependencies between them.

## 1.9.4 - 2022-03-28

- Cleaned up how temporary files are removed on exit.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 1.9.3 - 2022-02-09

- Added a way to set the retry delay per call.
- Error messages now say which field failed and why.
- Fixed a rare hang when two callers closed at once.
- Added support for a newer runtime and dropped the oldest one we supported.

## 1.9.2 - 2022-01-12

- Fixed a crash when the input held a byte order mark.
- Fixed a typo in a log message that made it hard to search for.

## 1.9.1 - 2021-12-24

- Added a command line flag to print the version and exit.
- Tests now run in a random order to catch hidden dependencies between them.
- The package no longer prints to standard output when it is used as a library.
- Fixed a typo in a log message that made it hard to search for.

