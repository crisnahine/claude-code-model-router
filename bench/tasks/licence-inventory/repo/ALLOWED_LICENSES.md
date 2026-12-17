# Allowed licences

We allow a third-party package in `vendor/` when its licence is on this list. Licences are named by their SPDX identifier.

| Identifier | Licence | Allowed |
| --- | --- | --- |
| `MIT` | MIT License | yes |
| `BSD-3-Clause` | BSD 3-Clause License | yes |
| `ISC` | ISC License | yes |
| `Apache-2.0` | Apache License, Version 2.0 | yes |
| `GPL-3.0-or-later` | GNU General Public License, version 3 or any later version | no |
| `MPL-2.0` | Mozilla Public License, version 2.0 | no |

A package that ships two licences, so that its users may pick either, is written as the two identifiers in alphabetical
order joined by ` OR `, such as `Apache-2.0 OR MIT`. It is allowed when at least one of its two licences is allowed.

The licence a package ships is the one its licence file holds. A licence named only in a README, a changelog or a
metadata field is not the package's licence. A package's version is the one its `METADATA` file states.
