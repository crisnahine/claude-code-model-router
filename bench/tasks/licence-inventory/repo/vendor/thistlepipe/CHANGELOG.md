# Changelog

All notable changes to this package are listed here, newest first.

## 1.17.2 (unreleased)

- Added an option to keep going after the first error.
- Fixed a rare hang when two callers closed at once.

## 1.17.1 - 2022-09-23

- Fixed a rare hang when two callers closed at once.
- Fixed output that came out in the wrong order on some systems.
- Sped up start-up by loading rarely used parts on demand.
- The default buffer is now larger, which makes big inputs faster.

## 1.17.0 - 2022-08-28

- Added a hook that runs after each item is processed.
- Cleaned up how temporary files are removed on exit.

## 1.16.1 - 2022-07-23

- Added a command line flag to print the version and exit.
- Added a hook that runs after each item is processed.
- Reading a file with a very long first line no longer uses a lot of memory.
- Sped up start-up by loading rarely used parts on demand.

## 1.16.0 - 2022-06-07

- Cleaned up how temporary files are removed on exit.
- The default buffer is now larger, which makes big inputs faster.

## 1.15.4 - 2022-05-19

- Added support for a newer runtime and dropped the oldest one we supported.
- Cleaned up how temporary files are removed on exit.
- Added a command line flag to print the version and exit.

## 1.15.3 - 2022-04-17

- Added a way to set the retry delay per call.
- Documented the limits of the cache and what happens when it is full.

## 1.15.2 - 2022-03-22

- Fixed an off-by-one error when a window ended exactly on a boundary.
- The default buffer is now larger, which makes big inputs faster.
- Tests now run in a random order to catch hidden dependencies between them.

## 1.15.1 - 2022-02-18

- Fixed a crash when the input held a byte order mark.
- Added a way to set the retry delay per call.
- Sped up start-up by loading rarely used parts on demand.

## 1.15.0 - 2022-01-17

- Reading a file with a very long first line no longer uses a lot of memory.
- The default buffer is now larger, which makes big inputs faster.
- Added a hook that runs after each item is processed.
- Added an option to keep going after the first error.

## 1.14.1 - 2021-12-11

- Added a hook that runs after each item is processed.
- Reading a file with a very long first line no longer uses a lot of memory.

## 1.14.0 - 2021-11-12

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added support for a newer runtime and dropped the oldest one we supported.

## 1.13.6 - 2021-10-21

- Fixed a case where a path with spaces was split in two.
- The default buffer is now larger, which makes big inputs faster.

## 1.13.5 - 2021-09-04

- Error messages now say which field failed and why.
- Cleaned up how temporary files are removed on exit.

## 1.13.4 - 2021-08-09

- Fixed output that came out in the wrong order on some systems.
- Error messages now say which field failed and why.

## 1.13.3 - 2021-07-10

- Fixed a case where a path with spaces was split in two.
- Sped up start-up by loading rarely used parts on demand.
- Added support for a newer runtime and dropped the oldest one we supported.

## 1.13.2 - 2021-06-26

- Added a way to set the retry delay per call.
- The default buffer is now larger, which makes big inputs faster.
- Reading a file with a very long first line no longer uses a lot of memory.
- Added support for a newer runtime and dropped the oldest one we supported.

## 1.13.1 - 2021-05-10

- Added a command line flag to print the version and exit.
- Fixed a crash when the input held a byte order mark.
- Fixed a rare hang when two callers closed at once.

## 1.13.0 - 2021-04-16

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Tests now run in a random order to catch hidden dependencies between them.
- Added a hook that runs after each item is processed.

## 1.12.1 - 2021-03-12

- Documented the limits of the cache and what happens when it is full.
- Fixed a crash when the input held a byte order mark.

## 1.12.0 - 2021-02-02

- Fixed a crash when the input held a byte order mark.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a case where a path with spaces was split in two.

## 1.11.3 - 2021-01-12

- Added a way to set the retry delay per call.
- Documented the limits of the cache and what happens when it is full.
- Added support for a newer runtime and dropped the oldest one we supported.
- Error messages now say which field failed and why.

