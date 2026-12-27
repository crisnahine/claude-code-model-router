# Recording policy

In force from Monday, 4 January 2027. The one from 2024 no longer counts, and the plan files were written by it.

The policy is for every programme in `plan/winter-2027.csv`, as [changed](../plan/changes.md) since. It says which of them have a job in a plan file, and
what is in it. A programme that isn't recorded has no job, and neither has one that is no longer in the plan. A job has the `id` of its programme as its name.

What an [agreement](agreements.md) says goes before the policy. It changes what it speaks of and nothing else.

## 1. What we record

| `origin` | Recorded? |
| :-- | :-- |
| `live` | Yes. |
| `tape` | No, since we have the tape. But with live `links` between the pieces it is recorded like a live one. |
| `network` | It comes from another station. Only if there is an agreement by which we may. |

A repeat is never recorded, whatever else is true of it. It has the programme that it repeats in `repeat_of`.

## 2. From when to when

A recording begins before its programme and ends after it:

| `kind` | Minutes before | Minutes after |
| :-- | --: | --: |
| `sport` | 5 | 30 |
| `concert`, `service` | 10 | 15 |
| all others | 2 | 5 |

## 3. For how long we keep it

The longest of these that is true of the programme:

| For | Kept for |
| :-- | :-- |
| every programme | 42 days |
| `news`, `talk`, `phone-in`, `council` | 90 days, for the right of reply |
| `children` | 180 days, for the youth office |
| `concert`, `drama` | 2 years |
| `council` | 5 years |
| a series in `plan/archive-series.txt` | always |

A year has 365 days.

## 4. Format and copies

`flac` for `music`, `concert` and `drama`, and for whatever is kept for a year or longer. `opus96` for all else.

Two copies of what is kept for a year or longer, and one of all else.

## 5. Where

On the line of its studio, in the file of the recorder that has this line on the day: see [lines.md](lines.md).
