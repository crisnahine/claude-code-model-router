# Changelog

All notable changes to this package are listed here, newest first.

## 3.8.4 (unreleased)

- Fixed a typo in a log message that made it hard to search for.
- Sped up start-up by loading rarely used parts on demand.

## 3.8.3 - 2023-12-02

- Fixed output that came out in the wrong order on some systems.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a hook that runs after each item is processed.
- The default buffer is now larger, which makes big inputs faster.

## 3.8.2 - 2023-11-17

- Error messages now say which field failed and why.
- Sped up start-up by loading rarely used parts on demand.

## 3.8.1 - 2023-10-01

- The package no longer prints to standard output when it is used as a library.
- The default buffer is now larger, which makes big inputs faster.
- Tests now run in a random order to catch hidden dependencies between them.

## 3.8.0 - 2023-09-13

- Documented the limits of the cache and what happens when it is full.
- Added a way to set the retry delay per call.
- The default buffer is now larger, which makes big inputs faster.

## 3.7.6 - 2023-08-25

- Added a hook that runs after each item is processed.
- Sped up start-up by loading rarely used parts on demand.
- Added support for a newer runtime and dropped the oldest one we supported.
- Cleaned up how temporary files are removed on exit.

## 3.7.5 - 2023-07-09

- Fixed a crash when the input held a byte order mark.
- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a rare hang when two callers closed at once.

## 3.7.4 - 2023-06-26

- Added a way to set the retry delay per call.
- Reading a file with a very long first line no longer uses a lot of memory.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 3.7.3 - 2023-05-16

- Fixed a case where a path with spaces was split in two.
- Fixed a rare hang when two callers closed at once.
- The package no longer prints to standard output when it is used as a library.
- Documented the limits of the cache and what happens when it is full.

## 3.7.2 - 2023-04-24

- The default buffer is now larger, which makes big inputs faster.
- Cleaned up how temporary files are removed on exit.
- The package no longer prints to standard output when it is used as a library.
- Documented the limits of the cache and what happens when it is full.

## 3.7.1 - 2023-03-24

- Reading a file with a very long first line no longer uses a lot of memory.
- Sped up start-up by loading rarely used parts on demand.
- Added an option to keep going after the first error.
- Fixed a crash when the input held a byte order mark.

## 3.7.0 - 2023-02-06

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a case where a path with spaces was split in two.
- Added an option to keep going after the first error.
- Documented the limits of the cache and what happens when it is full.

## 3.6.2 - 2023-01-02

- Fixed a rare hang when two callers closed at once.
- The default buffer is now larger, which makes big inputs faster.
- Added a hook that runs after each item is processed.

## 3.6.1 - 2022-12-20

- Fixed a rare hang when two callers closed at once.
- Cleaned up how temporary files are removed on exit.
- Documented the limits of the cache and what happens when it is full.

## 3.6.0 - 2022-11-13

- Fixed a case where a path with spaces was split in two.
- Added an option to keep going after the first error.

## 3.5.0 - 2022-10-03

- Fixed a typo in a log message that made it hard to search for.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 3.4.4 - 2022-09-23

- Added a command line flag to print the version and exit.
- Fixed a case where a path with spaces was split in two.
- The default buffer is now larger, which makes big inputs faster.
- Fixed a crash when the input held a byte order mark.

## 3.4.3 - 2022-08-26

- Added support for a newer runtime and dropped the oldest one we supported.
- Error messages now say which field failed and why.

## 3.4.2 - 2022-07-01

- Sped up start-up by loading rarely used parts on demand.
- Cleaned up how temporary files are removed on exit.
- Added a hook that runs after each item is processed.
- Added a command line flag to print the version and exit.

