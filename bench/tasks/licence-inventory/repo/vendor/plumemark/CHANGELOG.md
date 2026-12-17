# Changelog

All notable changes to this package are listed here, newest first.

## 2.7.6 (unreleased)

- Fixed a case where a path with spaces was split in two.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 2.7.5 - 2023-01-26

- Cleaned up how temporary files are removed on exit.
- Documented the limits of the cache and what happens when it is full.
- Fixed a rare hang when two callers closed at once.
- Sped up start-up by loading rarely used parts on demand.

## 2.7.4 - 2022-12-15

- Added support for a newer runtime and dropped the oldest one we supported.
- Documented the limits of the cache and what happens when it is full.
- Tests now run in a random order to catch hidden dependencies between them.
- Error messages now say which field failed and why.

## 2.7.3 - 2022-11-21

- Cleaned up how temporary files are removed on exit.
- Added an option to keep going after the first error.
- Error messages now say which field failed and why.
- Sped up start-up by loading rarely used parts on demand.

## 2.7.2 - 2022-10-19

- Fixed a case where a path with spaces was split in two.
- Sped up start-up by loading rarely used parts on demand.
- Fixed a rare hang when two callers closed at once.

## 2.7.1 - 2022-09-13

- Added a hook that runs after each item is processed.
- Documented the limits of the cache and what happens when it is full.
- Fixed a crash when the input held a byte order mark.
- The package no longer prints to standard output when it is used as a library.

## 2.7.0 - 2022-08-09

- Cleaned up how temporary files are removed on exit.
- Fixed a rare hang when two callers closed at once.
- Added support for a newer runtime and dropped the oldest one we supported.
- The default buffer is now larger, which makes big inputs faster.

## 2.6.5 - 2022-07-20

- Added support for a newer runtime and dropped the oldest one we supported.
- Tests now run in a random order to catch hidden dependencies between them.
- Fixed a typo in a log message that made it hard to search for.

## 2.6.4 - 2022-06-12

- Fixed output that came out in the wrong order on some systems.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Error messages now say which field failed and why.
- Documented the limits of the cache and what happens when it is full.

## 2.6.3 - 2022-05-10

- Fixed a crash when the input held a byte order mark.
- Fixed a typo in a log message that made it hard to search for.
- The default buffer is now larger, which makes big inputs faster.
- Fixed a rare hang when two callers closed at once.

## 2.6.2 - 2022-04-21

- Fixed a typo in a log message that made it hard to search for.
- Cleaned up how temporary files are removed on exit.
- Documented the limits of the cache and what happens when it is full.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 2.6.1 - 2022-03-22

- Reading a file with a very long first line no longer uses a lot of memory.
- Added a hook that runs after each item is processed.
- The default buffer is now larger, which makes big inputs faster.

## 2.6.0 - 2022-02-04

- Added a hook that runs after each item is processed.
- Sped up start-up by loading rarely used parts on demand.

## 2.5.5 - 2022-01-07

- Sped up start-up by loading rarely used parts on demand.
- Documented the limits of the cache and what happens when it is full.
- Added a command line flag to print the version and exit.
- Fixed a typo in a log message that made it hard to search for.

## 2.5.4 - 2021-12-27

- Fixed output that came out in the wrong order on some systems.
- Sped up start-up by loading rarely used parts on demand.
- Cleaned up how temporary files are removed on exit.
- Reading a file with a very long first line no longer uses a lot of memory.

## 2.5.3 - 2021-11-19

- Fixed a typo in a log message that made it hard to search for.
- Added a hook that runs after each item is processed.
- Added a way to set the retry delay per call.

## 2.5.2 - 2021-10-20

- Fixed a crash when the input held a byte order mark.
- Cleaned up how temporary files are removed on exit.
- Added a way to set the retry delay per call.
- The package no longer prints to standard output when it is used as a library.

## 2.5.1 - 2021-09-24

- Added an option to keep going after the first error.
- Fixed a rare hang when two callers closed at once.

