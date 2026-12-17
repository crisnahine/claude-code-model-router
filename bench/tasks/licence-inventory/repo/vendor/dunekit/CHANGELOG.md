# Changelog

All notable changes to this package are listed here, newest first.

## 4.9.0 (unreleased)

- Error messages now say which field failed and why.
- Added an option to keep going after the first error.

## 4.8.6 - 2026-11-16

- Fixed output that came out in the wrong order on some systems.
- Error messages now say which field failed and why.

## 4.8.5 - 2026-10-06

- Fixed a typo in a log message that made it hard to search for.
- Added a hook that runs after each item is processed.
- Documented the limits of the cache and what happens when it is full.
- Fixed a crash when the input held a byte order mark.

## 4.8.4 - 2026-09-12

- Added an option to keep going after the first error.
- Error messages now say which field failed and why.
- Added a hook that runs after each item is processed.
- Fixed a typo in a log message that made it hard to search for.

## 4.8.3 - 2026-08-19

- Fixed a rare hang when two callers closed at once.
- Added an option to keep going after the first error.
- Added a command line flag to print the version and exit.
- Sped up start-up by loading rarely used parts on demand.

## 4.8.2 - 2026-07-05

- Fixed a case where a path with spaces was split in two.
- Added a way to set the retry delay per call.

## 4.8.1 - 2026-06-07

- Added a hook that runs after each item is processed.
- Added support for a newer runtime and dropped the oldest one we supported.

## 4.8.0 - 2026-05-13

- Fixed a typo in a log message that made it hard to search for.
- Sped up start-up by loading rarely used parts on demand.

## 4.7.3 - 2026-04-13

- Added a hook that runs after each item is processed.
- The default buffer is now larger, which makes big inputs faster.
- Reading a file with a very long first line no longer uses a lot of memory.

## 4.7.2 - 2026-03-23

- Cleaned up how temporary files are removed on exit.
- Added a command line flag to print the version and exit.
- Fixed a typo in a log message that made it hard to search for.

## 4.7.1 - 2026-02-04

- Fixed a typo in a log message that made it hard to search for.
- The default buffer is now larger, which makes big inputs faster.
- Added a way to set the retry delay per call.

## 4.7.0 - 2026-01-28

- Added a way to set the retry delay per call.
- Added support for a newer runtime and dropped the oldest one we supported.
- Error messages now say which field failed and why.
- Fixed a crash when the input held a byte order mark.

## 4.6.5 - 2025-12-23

- The package no longer prints to standard output when it is used as a library.
- Fixed a case where a path with spaces was split in two.
- Reading a file with a very long first line no longer uses a lot of memory.

## 4.6.4 - 2025-11-03

- Sped up start-up by loading rarely used parts on demand.
- Added a hook that runs after each item is processed.
- The default buffer is now larger, which makes big inputs faster.
- Added a command line flag to print the version and exit.

## 4.6.3 - 2025-10-18

- Reading a file with a very long first line no longer uses a lot of memory.
- The package no longer prints to standard output when it is used as a library.
- Added a way to set the retry delay per call.
- Tests now run in a random order to catch hidden dependencies between them.

## 4.6.2 - 2025-09-25

- Tests now run in a random order to catch hidden dependencies between them.
- Reading a file with a very long first line no longer uses a lot of memory.

## 4.6.1 - 2025-08-05

- Added a hook that runs after each item is processed.
- Added a command line flag to print the version and exit.

## 4.6.0 - 2025-07-16

- Fixed a typo in a log message that made it hard to search for.
- The default buffer is now larger, which makes big inputs faster.

## 4.5.4 - 2025-06-16

- Documented the limits of the cache and what happens when it is full.
- Fixed a typo in a log message that made it hard to search for.

## 4.5.3 - 2025-05-19

- Added support for a newer runtime and dropped the oldest one we supported.
- Fixed output that came out in the wrong order on some systems.
- Fixed a case where a path with spaces was split in two.

## 4.5.2 - 2025-04-22

- Fixed a case where a path with spaces was split in two.
- Reading a file with a very long first line no longer uses a lot of memory.

## 4.5.1 - 2025-03-28

- Fixed a crash when the input held a byte order mark.
- Added a hook that runs after each item is processed.
- Cleaned up how temporary files are removed on exit.

