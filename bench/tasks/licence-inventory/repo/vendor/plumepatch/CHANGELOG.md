# Changelog

All notable changes to this package are listed here, newest first.

## 2.11.5 (unreleased)

- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed a crash when the input held a byte order mark.

## 2.11.4 - 2022-12-22

- Sped up start-up by loading rarely used parts on demand.
- Added a hook that runs after each item is processed.

## 2.11.3 - 2022-11-09

- Fixed output that came out in the wrong order on some systems.
- Added an option to keep going after the first error.
- Cleaned up how temporary files are removed on exit.
- Fixed a crash when the input held a byte order mark.

## 2.11.2 - 2022-10-13

- Error messages now say which field failed and why.
- Fixed output that came out in the wrong order on some systems.
- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a typo in a log message that made it hard to search for.

## 2.11.1 - 2022-09-28

- Added a hook that runs after each item is processed.
- The package no longer prints to standard output when it is used as a library.
- Sped up start-up by loading rarely used parts on demand.

## 2.11.0 - 2022-08-05

- Tests now run in a random order to catch hidden dependencies between them.
- Documented the limits of the cache and what happens when it is full.

## 2.10.1 - 2022-07-23

- Added support for a newer runtime and dropped the oldest one we supported.
- Documented the limits of the cache and what happens when it is full.

## 2.10.0 - 2022-06-19

- Fixed an off-by-one error when a window ended exactly on a boundary.
- The default buffer is now larger, which makes big inputs faster.
- Fixed a rare hang when two callers closed at once.

## 2.9.1 - 2022-05-15

- Tests now run in a random order to catch hidden dependencies between them.
- The package no longer prints to standard output when it is used as a library.

## 2.9.0 - 2022-04-28

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a rare hang when two callers closed at once.
- Cleaned up how temporary files are removed on exit.

## 2.8.0 - 2022-03-05

- Fixed a crash when the input held a byte order mark.
- Fixed a typo in a log message that made it hard to search for.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 2.7.6 - 2022-02-24

- Fixed a typo in a log message that made it hard to search for.
- The package no longer prints to standard output when it is used as a library.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.7.5 - 2022-01-23

- Reading a file with a very long first line no longer uses a lot of memory.
- Cleaned up how temporary files are removed on exit.

## 2.7.4 - 2021-12-09

- The package no longer prints to standard output when it is used as a library.
- Added a command line flag to print the version and exit.
- Tests now run in a random order to catch hidden dependencies between them.
- Error messages now say which field failed and why.

## 2.7.3 - 2021-11-07

- Cleaned up how temporary files are removed on exit.
- Fixed a case where a path with spaces was split in two.
- Added a command line flag to print the version and exit.

## 2.7.2 - 2021-10-19

- The default buffer is now larger, which makes big inputs faster.
- Fixed a rare hang when two callers closed at once.
- Documented the limits of the cache and what happens when it is full.
- Sped up start-up by loading rarely used parts on demand.

## 2.7.1 - 2021-09-04

- The package no longer prints to standard output when it is used as a library.
- Fixed a typo in a log message that made it hard to search for.

## 2.7.0 - 2021-08-20

- Fixed a case where a path with spaces was split in two.
- Fixed a crash when the input held a byte order mark.
- Added a way to set the retry delay per call.

## 2.6.2 - 2021-07-05

- Fixed a case where a path with spaces was split in two.
- Sped up start-up by loading rarely used parts on demand.
- Added a hook that runs after each item is processed.

## 2.6.1 - 2021-06-11

- Cleaned up how temporary files are removed on exit.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a way to set the retry delay per call.
- Fixed output that came out in the wrong order on some systems.

## 2.6.0 - 2021-05-20

- The default buffer is now larger, which makes big inputs faster.
- Fixed output that came out in the wrong order on some systems.
- Added an option to keep going after the first error.
- Added a way to set the retry delay per call.

