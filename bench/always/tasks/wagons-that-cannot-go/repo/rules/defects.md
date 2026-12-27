# Findings

An inspector writes a report for each wagon where something was found, with a number for each finding.

A finding is **open** until a workshop sheet that is `released` names its report and its number. A sheet that names another finding of the same report doesn't close it, and neither does a sheet that is still `open`. When a report replaces an earlier one, the findings of the earlier one are gone, and those of the new one count.

| Code | Finding | An open one keeps the wagon here |
| :-- | :-- | :-- |
| 11 | Flat spot on a wheel | when it is longer than 60 mm, and when it is longer than 40 mm on a wagon with an axle load of more than 18.0 t ([weights.md](weights.md)) |
| 12 | Brake block worn | when less than 10 mm are left |
| 13 | Buffer height | when it is under 940 mm or over 1,065 mm |
| 21 | Door doesn't lock | when the wagon is loaded |
| 22 | Load has shifted | always |
| 31 | Brake isolated | never by itself, but see the rule `brake` in [acceptance.md](acceptance.md) |
| 41 | Writing can't be read | never |
| 42 | Tank leaks | always |

`defect` is one reason, however many findings there are.
