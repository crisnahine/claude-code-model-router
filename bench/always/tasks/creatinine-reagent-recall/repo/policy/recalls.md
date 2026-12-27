# When a maker recalls a reagent

In force since 1 March 2026. The laboratory lead signs the list that comes out of it.

## 1. Suspect measurements

1.1 A measurement is **suspect** when the bottle that it was made with is one that the maker names, and when it was made in the
time for which the maker says that results are wrong.

1.2 A bottle was **opened** when it went into use for the first time, on whichever analyser that was. Its time doesn't start
again when it's moved to another analyser or put back after a break.

1.3 An analyser that is offline goes on measuring but doesn't write its reagent log. What people did with the bottles in the
meantime is in its bench book, and counts as if the log had it.

## 2. Which samples we follow up

2.1 What counts is what the ward has now: for each test of a sample, the last report. A report that was replaced by a later one
doesn't count any more. A measurement that no report names never did. And where the last report is `withdrawn`, the ward has
nothing.

2.2 We follow up a sample when the last report of any of its tests rests on a suspect measurement. Tests that are worked out
from others, such as eGFR and ACR, are no exception.

2.3 There are two cases in which we leave a sample out all the same:

- It is blood, and the suspect creatinine was measured **under 45 µmol/L**. Even if that is a quarter too low, the patient is
  fine. 1 mg/dL is 88.4 µmol/L. For urine there is no such limit.
- The patient has a **newer sample of the same kind**, one that was collected later, and a last report of that newer sample
  rests on a creatinine measurement that isn't suspect. There are two kinds, blood and urine. Serum and plasma are both blood.

## 3. What happens with each of them

The first of these that fits:

1. **`note`**: the patient has died. We put a note into the file.
2. **`repeat`**: the sample is still in the store, there is enough left of it, and on the day of the repeats it isn't too old
   ([storage.md](storage.md)). We measure it again.
3. **`recollect`**: the patient is in the hospital, which means that `patients/stays.csv` has a stay without an end. The ward
   takes a new sample.
4. **`letter`**: everybody else. Whoever asked for the test gets a letter.
