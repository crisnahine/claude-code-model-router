# Changelog

All notable changes to this package are listed here, newest first.

## 1.17.0 (unreleased)

- Fixed output that came out in the wrong order on some systems.
- Fixed a rare hang when two callers closed at once.

## 1.16.3 - 2025-02-17

- Added a hook that runs after each item is processed.
- Sped up start-up by loading rarely used parts on demand.
- The package no longer prints to standard output when it is used as a library.

## 1.16.2 - 2025-01-25

- Added a way to set the retry delay per call.
- The package no longer prints to standard output when it is used as a library.
- Fixed a typo in a log message that made it hard to search for.
- Fixed an off-by-one error when a window ended exactly on a boundary.

## 1.16.1 - 2024-12-27

- Tests now run in a random order to catch hidden dependencies between them.
- Added a way to set the retry delay per call.

## 1.16.0 - 2024-11-27

- The package no longer prints to standard output when it is used as a library.
- The default buffer is now larger, which makes big inputs faster.
- Cleaned up how temporary files are removed on exit.

## 1.15.3 - 2024-10-21

- Fixed an off-by-one error when a window ended exactly on a boundary.
- Added a way to set the retry delay per call.

## 1.15.2 - 2024-09-02

- Cleaned up how temporary files are removed on exit.
- Fixed a typo in a log message that made it hard to search for.
- Fixed an off-by-one error when a window ended exactly on a boundary.
- Fixed a crash when the input held a byte order mark.

## 1.15.1 - 2024-08-14

- Added a hook that runs after each item is processed.
- Fixed a rare hang when two callers closed at once.
- The default buffer is now larger, which makes big inputs faster.
- Fixed a case where a path with spaces was split in two.

## 1.15.0 - 2024-07-21

- Added an option to keep going after the first error.
- The package no longer prints to standard output when it is used as a library.
- Fixed a rare hang when two callers closed at once.

## 1.14.1 - 2024-06-10

- Reading a file with a very long first line no longer uses a lot of memory.
- The package no longer prints to standard output when it is used as a library.
- Fixed a typo in a log message that made it hard to search for.

## 1.14.0 - 2024-05-22

- Added support for a newer runtime and dropped the oldest one we supported.
- Sped up start-up by loading rarely used parts on demand.

## 1.13.2 - 2024-04-15

- Sped up start-up by loading rarely used parts on demand.
- Fixed output that came out in the wrong order on some systems.
- Added an option to keep going after the first error.

## 1.13.1 - 2024-03-21

- The package no longer prints to standard output when it is used as a library.
- Reading a file with a very long first line no longer uses a lot of memory.

## 1.13.0 - 2024-02-20

- The default buffer is now larger, which makes big inputs faster.
- Error messages now say which field failed and why.
- Fixed a typo in a log message that made it hard to search for.
- Cleaned up how temporary files are removed on exit.

## 1.12.1 - 2024-01-23

- Sped up start-up by loading rarely used parts on demand.
- The default buffer is now larger, which makes big inputs faster.
- Fixed output that came out in the wrong order on some systems.

## 1.12.0 - 2023-12-06

- The default buffer is now larger, which makes big inputs faster.
- Cleaned up how temporary files are removed on exit.
- The package no longer prints to standard output when it is used as a library.

## 1.11.3 - 2023-11-17

- Fixed output that came out in the wrong order on some systems.
- Fixed a typo in a log message that made it hard to search for.
- Added a hook that runs after each item is processed.

## 1.11.2 - 2023-10-15

- Fixed a crash when the input held a byte order mark.
- Fixed a typo in a log message that made it hard to search for.

## 1.11.1 - 2023-09-08

- Reading a file with a very long first line no longer uses a lot of memory.
- The package no longer prints to standard output when it is used as a library.

## 1.11.0 - 2023-08-03

- Fixed a typo in a log message that made it hard to search for.
- Added an option to keep going after the first error.

## 1.10.6 - 2023-07-26

- Added an option to keep going after the first error.
- Tests now run in a random order to catch hidden dependencies between them.
- The default buffer is now larger, which makes big inputs faster.
- Fixed a case where a path with spaces was split in two.

