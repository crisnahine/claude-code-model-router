# Changelog

All notable changes to this package are listed here, newest first.

## 2.7.8 (unreleased)

- Added a command line flag to print the version and exit.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 2.7.7 - 2025-04-18

- Added an option to keep going after the first error.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a rare hang when two callers closed at once.
- Cleaned up how temporary files are removed on exit.

## 2.7.6 - 2025-03-23

- Fixed a crash when the input held a byte order mark.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.7.5 - 2025-02-05

- Tests now run in a random order to catch hidden dependencies between them.
- Documented the limits of the cache and what happens when it is full.
- Fixed a case where a path with spaces was split in two.
- Added an option to keep going after the first error.

## 2.7.4 - 2025-01-13

- Fixed a case where a path with spaces was split in two.
- The default buffer is now larger, which makes big inputs faster.

## 2.7.3 - 2024-12-22

- Added support for a newer runtime and dropped the oldest one we supported.
- Cleaned up how temporary files are removed on exit.

## 2.7.2 - 2024-11-15

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a hook that runs after each item is processed.

## 2.7.1 - 2024-10-26

- Error messages now say which field failed and why.
- The default buffer is now larger, which makes big inputs faster.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 2.7.0 - 2024-09-21

- Cleaned up how temporary files are removed on exit.
- Added a command line flag to print the version and exit.
- Fixed a crash when the input held a byte order mark.

## 2.6.1 - 2024-08-27

- Fixed a rare hang when two callers closed at once.
- Added an option to keep going after the first error.
- Fixed a crash when the input held a byte order mark.
- Added support for a newer runtime and dropped the oldest one we supported.

## 2.6.0 - 2024-07-05

- Tests now run in a random order to catch hidden dependencies between them.
- Added support for a newer runtime and dropped the oldest one we supported.
- Added a command line flag to print the version and exit.
- Added an option to keep going after the first error.

## 2.5.5 - 2024-06-10

- Added support for a newer runtime and dropped the oldest one we supported.
- Sped up start-up by loading rarely used parts on demand.

## 2.5.4 - 2024-05-17

- Documented the limits of the cache and what happens when it is full.
- The default buffer is now larger, which makes big inputs faster.

## 2.5.3 - 2024-04-15

- Fixed a rare hang when two callers closed at once.
- Reading a file with a very long first line no longer uses a lot of memory.
- Tests now run in a random order to catch hidden dependencies between them.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 2.5.2 - 2024-03-06

- Added an option to keep going after the first error.
- Added a hook that runs after each item is processed.

## 2.5.1 - 2024-02-05

- Fixed a typo in a log message that made it hard to search for.
- Added an option to keep going after the first error.
- Added a hook that runs after each item is processed.
- Tests now run in a random order to catch hidden dependencies between them.

## 2.5.0 - 2024-01-20

- Sped up start-up by loading rarely used parts on demand.
- Added a way to set the retry delay per call.
- Fixed a rare hang when two callers closed at once.

## 2.4.2 - 2023-12-03

- Added a hook that runs after each item is processed.
- Cleaned up how temporary files are removed on exit.

## 2.4.1 - 2023-11-15

- Fixed a crash when the input held a byte order mark.
- Fixed a typo in a log message that made it hard to search for.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Reading a file with a very long first line no longer uses a lot of memory.

## 2.4.0 - 2023-10-28

- The default buffer is now larger, which makes big inputs faster.
- Added an option to keep going after the first error.

## 2.3.6 - 2023-09-05

- Added an option to keep going after the first error.
- Added a command line flag to print the version and exit.
- Added support for a newer runtime and dropped the oldest one we supported.
- Reading a file with a very long first line no longer uses a lot of memory.

