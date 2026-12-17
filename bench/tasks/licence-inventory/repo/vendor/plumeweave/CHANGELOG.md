# Changelog

All notable changes to this package are listed here, newest first.

## 1.7.0 (unreleased)

- Fixed a case where a path with spaces was split in two.
- The package no longer prints to standard output when it is used as a library.

## 1.6.9 - 2023-07-17

- Reading a file with a very long first line no longer uses a lot of memory.
- Documented the limits of the cache and what happens when it is full.
- The default buffer is now larger, which makes big inputs faster.

## 1.6.8 - 2023-06-04

- Fixed a crash when the input held a byte order mark.
- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed output that came out in the wrong order on some systems.
- Cleaned up how temporary files are removed on exit.

## 1.6.7 - 2023-05-19

- Documented the limits of the cache and what happens when it is full.
- The package no longer prints to standard output when it is used as a library.
- Added a hook that runs after each item is processed.

## 1.6.6 - 2023-04-25

- Fixed a typo in a log message that made it hard to search for.
- Sped up start-up by loading rarely used parts on demand.

## 1.6.5 - 2023-03-09

- Reading a file with a very long first line no longer uses a lot of memory.
- The package no longer prints to standard output when it is used as a library.
- Documented the limits of the cache and what happens when it is full.
- Fixed a case where a path with spaces was split in two.

## 1.6.4 - 2023-02-23

- Error messages now say which field failed and why.
- Added an option to keep going after the first error.

## 1.6.3 - 2023-01-12

- Tests now run in a random order to catch hidden dependencies between them.
- The default buffer is now larger, which makes big inputs faster.

## 1.6.2 - 2022-12-16

- Error messages now say which field failed and why.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a typo in a log message that made it hard to search for.

## 1.6.1 - 2022-11-18

- Fixed a typo in a log message that made it hard to search for.
- Fixed a crash when the input held a byte order mark.
- Added a hook that runs after each item is processed.

## 1.6.0 - 2022-10-01

- Added an option to keep going after the first error.
- Tests now run in a random order to catch hidden dependencies between them.
- Cleaned up how temporary files are removed on exit.

## 1.5.3 - 2022-09-16

- Cleaned up how temporary files are removed on exit.
- Fixed a rare hang when two callers closed at once.

## 1.5.2 - 2022-08-17

- Fixed a crash when the input held a byte order mark.
- Added a way to set the retry delay per call.
- Fixed output that came out in the wrong order on some systems.

## 1.5.1 - 2022-07-12

- Fixed a rare hang when two callers closed at once.
- Added a way to set the retry delay per call.
- Fixed a crash when the input held a byte order mark.
- Sped up start-up by loading rarely used parts on demand.

## 1.5.0 - 2022-06-02

- Fixed a case where a path with spaces was split in two.
- Error messages now say which field failed and why.

## 1.4.0 - 2022-05-10

- Added a command line flag to print the version and exit.
- Added a hook that runs after each item is processed.
- Tests now run in a random order to catch hidden dependencies between them.
- The default buffer is now larger, which makes big inputs faster.

## 1.3.6 - 2022-04-23

- Fixed a typo in a log message that made it hard to search for.
- Added a hook that runs after each item is processed.

## 1.3.5 - 2022-03-08

- Error messages now say which field failed and why.
- Fixed a crash when the input held a byte order mark.
- The default buffer is now larger, which makes big inputs faster.

## 1.3.4 - 2022-02-07

- Added support for a newer runtime and dropped the oldest one we supported.
- The default buffer is now larger, which makes big inputs faster.

## 1.3.3 - 2022-01-23

- Fixed a case where a path with spaces was split in two.
- Reading a file with a very long first line no longer uses a lot of memory.

## 1.3.2 - 2021-12-01

- Sped up start-up by loading rarely used parts on demand.
- Fixed a typo in a log message that made it hard to search for.
- Added an option to keep going after the first error.

## 1.3.1 - 2021-11-04

- Added an option to keep going after the first error.
- Added a command line flag to print the version and exit.
- Fixed a typo in a log message that made it hard to search for.
- Fixed a case where a path with spaces was split in two.

