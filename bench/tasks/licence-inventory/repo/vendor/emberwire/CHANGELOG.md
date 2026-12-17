# Changelog

All notable changes to this package are listed here, newest first.

## 4.15.4 (unreleased)

- Documented the limits of the cache and what happens when it is full.
- Added a hook that runs after each item is processed.

## 4.15.3 - 2022-05-19

- Sped up start-up by loading rarely used parts on demand.
- Fixed a crash when the input held a byte order mark.
- The default buffer is now larger, which makes big inputs faster.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 4.15.2 - 2022-04-15

- Error messages now say which field failed and why.
- Sped up start-up by loading rarely used parts on demand.

## 4.15.1 - 2022-03-04

- Added an option to keep going after the first error.
- Added support for a newer runtime and dropped the oldest one we supported.

## 4.15.0 - 2022-02-26

- Fixed a typo in a log message that made it hard to search for.
- The default buffer is now larger, which makes big inputs faster.
- Fixed a crash when the input held a byte order mark.

## 4.14.0 - 2022-01-23

- The package no longer prints to standard output when it is used as a library.
- Added a hook that runs after each item is processed.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 4.13.1 - 2021-12-27

- The default buffer is now larger, which makes big inputs faster.
- Fixed a rare hang when two callers closed at once.
- Cleaned up how temporary files are removed on exit.

## 4.13.0 - 2021-11-09

- The default buffer is now larger, which makes big inputs faster.
- Reading a file with a very long first line no longer uses a lot of memory.
- Added support for a newer runtime and dropped the oldest one we supported.
- Error messages now say which field failed and why.

## 4.12.6 - 2021-10-03

- Added an option to keep going after the first error.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 4.12.5 - 2021-09-06

- Fixed a crash when the input held a byte order mark.
- The default buffer is now larger, which makes big inputs faster.
- Fixed a typo in a log message that made it hard to search for.

## 4.12.4 - 2021-08-23

- Fixed a rare hang when two callers closed at once.
- Added a hook that runs after each item is processed.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.12.3 - 2021-07-20

- Documented the limits of the cache and what happens when it is full.
- The package no longer prints to standard output when it is used as a library.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.12.2 - 2021-06-18

- Cleaned up how temporary files are removed on exit.
- Fixed a case where a path with spaces was split in two.
- Fixed a typo in a log message that made it hard to search for.

## 4.12.1 - 2021-05-16

- Added a way to set the retry delay per call.
- Fixed a typo in a log message that made it hard to search for.
- Fixed a rare hang when two callers closed at once.
- The package no longer prints to standard output when it is used as a library.

## 4.12.0 - 2021-04-09

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added an option to keep going after the first error.
- Added a way to set the retry delay per call.
- Fixed a typo in a log message that made it hard to search for.

## 4.11.1 - 2021-03-05

- The package no longer prints to standard output when it is used as a library.
- Fixed output that came out in the wrong order on some systems.
- Error messages now say which field failed and why.
- Reading a file with a very long first line no longer uses a lot of memory.

## 4.11.0 - 2021-02-19

- Sped up start-up by loading rarely used parts on demand.
- Fixed output that came out in the wrong order on some systems.
- Fixed a case where a path with spaces was split in two.

## 4.10.2 - 2021-01-24

- Added an option to keep going after the first error.
- Fixed a rare hang when two callers closed at once.
- Fixed a case where a path with spaces was split in two.

## 4.10.1 - 2020-12-06

- Fixed a crash when the input held a byte order mark.
- Added a command line flag to print the version and exit.
- Cleaned up how temporary files are removed on exit.
- Added support for a newer runtime and dropped the oldest one we supported.

## 4.10.0 - 2020-11-12

- Fixed a rare hang when two callers closed at once.
- Fixed a typo in a log message that made it hard to search for.
- Fixed a case where a path with spaces was split in two.
- Reading a file with a very long first line no longer uses a lot of memory.

