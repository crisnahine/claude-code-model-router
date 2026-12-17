# Changelog

All notable changes to this package are listed here, newest first.

## 2.12.4 (unreleased)

- Added a hook that runs after each item is processed.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.12.3 - 2024-06-10

- Cleaned up how temporary files are removed on exit.
- The package no longer prints to standard output when it is used as a library.
- Fixed a crash when the input held a byte order mark.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 2.12.2 - 2024-05-28

- Sped up start-up by loading rarely used parts on demand.
- Reading a file with a very long first line no longer uses a lot of memory.

## 2.12.1 - 2024-04-10

- Added a way to set the retry delay per call.
- The package no longer prints to standard output when it is used as a library.

## 2.12.0 - 2024-03-16

- Added support for a newer runtime and dropped the oldest one we supported.
- Added a hook that runs after each item is processed.

## 2.11.0 - 2024-02-15

- Fixed output that came out in the wrong order on some systems.
- The default buffer is now larger, which makes big inputs faster.
- Tests now run in a random order to catch hidden dependencies between them.
- Added a hook that runs after each item is processed.

## 2.10.5 - 2024-01-07

- Error messages now say which field failed and why.
- Added a way to set the retry delay per call.

## 2.10.4 - 2023-12-24

- Fixed a typo in a log message that made it hard to search for.
- Added support for a newer runtime and dropped the oldest one we supported.
- Added a way to set the retry delay per call.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.10.3 - 2023-11-27

- Added an option to keep going after the first error.
- Sped up start-up by loading rarely used parts on demand.
- The default buffer is now larger, which makes big inputs faster.

## 2.10.2 - 2023-10-16

- Fixed output that came out in the wrong order on some systems.
- The default buffer is now larger, which makes big inputs faster.
- Added a hook that runs after each item is processed.

## 2.10.1 - 2023-09-17

- Fixed a case where a path with spaces was split in two.
- Sped up start-up by loading rarely used parts on demand.
- Error messages now say which field failed and why.

## 2.10.0 - 2023-08-18

- The package no longer prints to standard output when it is used as a library.
- Added support for a newer runtime and dropped the oldest one we supported.

## 2.9.3 - 2023-07-16

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a crash when the input held a byte order mark.

## 2.9.2 - 2023-06-20

- The default buffer is now larger, which makes big inputs faster.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a command line flag to print the version and exit.

## 2.9.1 - 2023-05-19

- Added a hook that runs after each item is processed.
- Documented the limits of the cache and what happens when it is full.
- Cleaned up how temporary files are removed on exit.

## 2.9.0 - 2023-04-22

- Added a way to set the retry delay per call.
- Documented the limits of the cache and what happens when it is full.
- Fixed a case where a path with spaces was split in two.
- Sped up start-up by loading rarely used parts on demand.

## 2.8.5 - 2023-03-27

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed a rare hang when two callers closed at once.
- Documented the limits of the cache and what happens when it is full.
- Reading a file with a very long first line no longer uses a lot of memory.

## 2.8.4 - 2023-02-25

- Added a command line flag to print the version and exit.
- Fixed a crash when the input held a byte order mark.
- Fixed a typo in a log message that made it hard to search for.

## 2.8.3 - 2023-01-26

- Sped up start-up by loading rarely used parts on demand.
- Added a command line flag to print the version and exit.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.8.2 - 2022-12-16

- Fixed a crash when the input held a byte order mark.
- The default buffer is now larger, which makes big inputs faster.
- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed output that came out in the wrong order on some systems.

