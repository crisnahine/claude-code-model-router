# Changelog

All notable changes to this package are listed here, newest first.

## 2.7.0 (unreleased)

- Added a way to set the retry delay per call.
- Error messages now say which field failed and why.

## 2.6.5 - 2022-08-28

- Added a way to set the retry delay per call.
- Cleaned up how temporary files are removed on exit.
- Fixed a crash when the input held a byte order mark.

## 2.6.4 - 2022-07-25

- Sped up start-up by loading rarely used parts on demand.
- Added an option to keep going after the first error.

## 2.6.3 - 2022-06-06

- Fixed a crash when the input held a byte order mark.
- The package no longer prints to standard output when it is used as a library.
- Documented the limits of the cache and what happens when it is full.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.6.2 - 2022-05-11

- Added an option to keep going after the first error.
- Fixed output that came out in the wrong order on some systems.

## 2.6.1 - 2022-04-02

- Added a command line flag to print the version and exit.
- Sped up start-up by loading rarely used parts on demand.
- Reading a file with a very long first line no longer uses a lot of memory.

## 2.6.0 - 2022-03-07

- Fixed a case where a path with spaces was split in two.
- Added support for a newer runtime and dropped the oldest one we supported.

## 2.5.2 - 2022-02-09

- Added a hook that runs after each item is processed.
- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a typo in a log message that made it hard to search for.

## 2.5.1 - 2022-01-27

- Sped up start-up by loading rarely used parts on demand.
- Added support for a newer runtime and dropped the oldest one we supported.
- Reading a file with a very long first line no longer uses a lot of memory.
- Added an option to keep going after the first error.

## 2.5.0 - 2021-12-23

- Added a hook that runs after each item is processed.
- Sped up start-up by loading rarely used parts on demand.
- The default buffer is now larger, which makes big inputs faster.

## 2.4.3 - 2021-11-01

- Added a command line flag to print the version and exit.
- Fixed a rare hang when two callers closed at once.
- Documented the limits of the cache and what happens when it is full.

## 2.4.2 - 2021-10-07

- Documented the limits of the cache and what happens when it is full.
- Added a way to set the retry delay per call.

## 2.4.1 - 2021-09-25

- Added a way to set the retry delay per call.
- Added support for a newer runtime and dropped the oldest one we supported.

## 2.4.0 - 2021-08-13

- Added a way to set the retry delay per call.
- Fixed a crash when the input held a byte order mark.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Sped up start-up by loading rarely used parts on demand.

## 2.3.0 - 2021-07-01

- Cleaned up how temporary files are removed on exit.
- Added support for a newer runtime and dropped the oldest one we supported.
- Reading a file with a very long first line no longer uses a lot of memory.

## 2.2.6 - 2021-06-15

- Cleaned up how temporary files are removed on exit.
- Added an option to keep going after the first error.
- Fixed a typo in a log message that made it hard to search for.
- Error messages now say which field failed and why.

## 2.2.5 - 2021-05-25

- Added a hook that runs after each item is processed.
- Error messages now say which field failed and why.

## 2.2.4 - 2021-04-10

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a rare hang when two callers closed at once.

## 2.2.3 - 2021-03-08

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Sped up start-up by loading rarely used parts on demand.
- Added support for a newer runtime and dropped the oldest one we supported.

## 2.2.2 - 2021-02-20

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed output that came out in the wrong order on some systems.

## 2.2.1 - 2021-01-18

- Tests now run in a random order to catch hidden dependencies between them.
- Cleaned up how temporary files are removed on exit.

## 2.2.0 - 2020-12-17

- The package no longer prints to standard output when it is used as a library.
- Fixed output that came out in the wrong order on some systems.
- Tests now run in a random order to catch hidden dependencies between them.
- Fixed a typo in a log message that made it hard to search for.

