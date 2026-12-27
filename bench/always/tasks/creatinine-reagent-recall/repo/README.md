# Laboratory files, Ostermead hospital

What went through our laboratory from 9 November to 7 December 2026, 12:00, when these files were exported. They are complete
up to that moment.

| Path | What is in it |
| :-- | :-- |
| `recall/` | The letters from Brannock, who make our reagents, and our plan for this recall |
| `policy/recalls.md` | What we do when a maker recalls a reagent |
| `policy/storage.md` | How long a sample keeps, and how much of it a test needs |
| `policy/tests.csv` | Our tests |
| `analysers/analysers.csv` | Our three analysers |
| `analysers/<name>/reagents.csv` | What an analyser writes down about its reagent bottles |
| `analysers/<name>/results-<week>.csv` | Every measurement that an analyser made |
| `bench-book/<name>.md` | What people write by hand about an analyser |
| `reports/<week>.csv` | What the laboratory told the wards, in the order in which it went out |
| `samples/register.csv` | Every sample that came in |
| `samples/store.csv` | The samples that are still here, as counted on 7 December |
| `patients/patients.csv`, `patients/stays.csv` | Who the samples are from, and their stays in the hospital |
| `tools/sample.mjs` | `node tools/sample.mjs S-1109-001` shows the lines that these files have on one sample |

**Times.** An analyser writes its own files (`reagents.csv`, `results-*.csv`) on its own clock, and `analysers.csv` says which
one that is. All other times, those in the bench books too, are on the hospital's clock. It was one hour ahead of UTC all
through this period.

**Reagents.** A bottle has the number of the article, a lot and a number within its lot. The log of an analyser has three
events: `loaded` when somebody puts a closed bottle into the analyser, `in use` when the analyser starts to take reagent from
it, and `removed` when somebody takes it out. An analyser takes the reagent for a test from one bottle at a time: the one that
went `in use` last.

**Measurements and reports.** Each measurement has a number (`run`). A report names the measurements that it rests on, with a
space between them when there are several. Its status is `final` for the first report of a test, `corrected` for a later one
that takes its place, and `withdrawn` when the laboratory took the result back and gave no other. Samples whose number starts
with `QC` are controls, which belong to nobody.
