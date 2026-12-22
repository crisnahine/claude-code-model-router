# Changelog

All notable changes to this package are listed here, newest first.

## 2.18.0 (unreleased)

- Fixed a crash when the input held a byte order mark.
- Cleaned up how temporary files are removed on exit.

## 2.17.6 - 2022-03-13

- The default buffer is now larger, which makes big inputs faster.
- Added a hook that runs after each item is processed.

## 2.17.5 - 2022-02-18

- Added a way to set the retry delay per call.
- Cleaned up how temporary files are removed on exit.
- Error messages now say which field failed and why.
- Fixed a crash when the input held a byte order mark.

## 2.17.4 - 2022-01-06

- Added a way to set the retry delay per call.
- The package no longer prints to standard output when it is used as a library.
- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a case where a path with spaces was split in two.

## 2.17.3 - 2021-12-03

- The default buffer is now larger, which makes big inputs faster.
- The package no longer prints to standard output when it is used as a library.
- Added support for a newer runtime and dropped the oldest one we supported.
- Added a command line flag to print the version and exit.

## 2.17.2 - 2021-11-20

- Cleaned up how temporary files are removed on exit.
- Fixed a typo in a log message that made it hard to search for.

## 2.17.1 - 2021-10-06

- Fixed an off-by-one error when a window ended exactly on a boundary.
- The default buffer is now larger, which makes big inputs faster.

## 2.17.0 - 2021-09-03

- The default buffer is now larger, which makes big inputs faster.
- Added a command line flag to print the version and exit.

## 2.16.3 - 2021-08-08

- Error messages now say which field failed and why.
- Fixed a rare hang when two callers closed at once.
- Fixed output that came out in the wrong order on some systems.

## 2.16.2 - 2021-07-12

- Added a way to set the retry delay per call.
- Reading a file with a very long first line no longer uses a lot of memory.

## 2.16.1 - 2021-06-07

- Fixed a rare hang when two callers closed at once.
- Fixed output that came out in the wrong order on some systems.

## 2.16.0 - 2021-05-12

- Added a hook that runs after each item is processed.
- Error messages now say which field failed and why.

## 2.15.2 - 2021-04-19

- Fixed a case where a path with spaces was split in two.
- Fixed a typo in a log message that made it hard to search for.

## 2.15.1 - 2021-03-24

- Fixed a rare hang when two callers closed at once.
- Documented the limits of the cache and what happens when it is full.

## 2.15.0 - 2021-02-13

- Fixed a rare hang when two callers closed at once.
- Fixed a case where a path with spaces was split in two.
- Added a command line flag to print the version and exit.
- Added support for a newer runtime and dropped the oldest one we supported.

## 2.14.4 - 2021-01-21

- Added a way to set the retry delay per call.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.14.3 - 2020-12-11

- Added support for a newer runtime and dropped the oldest one we supported.
- Error messages now say which field failed and why.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.14.2 - 2020-11-11

- Tests now run in a random order to catch hidden dependencies between them.
- Fixed a rare hang when two callers closed at once.
- Added support for a newer runtime and dropped the oldest one we supported.
- Documented the limits of the cache and what happens when it is full.

## 2.14.1 - 2020-10-18

- Error messages now say which field failed and why.
- Fixed a case where a path with spaces was split in two.
- Added an option to keep going after the first error.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.14.0 - 2020-09-02

- Added a way to set the retry delay per call.
- Cleaned up how temporary files are removed on exit.

## 2.13.0 - 2020-08-28

- Added support for a newer runtime and dropped the oldest one we supported.
- Added a command line flag to print the version and exit.

## 2.12.1 - 2020-07-22

- Error messages now say which field failed and why.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Documented the limits of the cache and what happens when it is full.
- Added an option to keep going after the first error.

