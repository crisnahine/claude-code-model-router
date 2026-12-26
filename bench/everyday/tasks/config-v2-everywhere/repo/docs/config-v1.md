# Config v1

INI files, read by `confkit/v1.py`. Six jobs still use it. This page says how a value is found, since the files alone don't tell.

## Which files

A job's settings for an environment come from up to three files:

1. `config/<job>/<env>.ini`, such as `config/rates/production.ini`.
2. `config/<job>/base.ini`.
3. `config/defaults.ini`, shared by all jobs.

On a developer's own machine the environment is `development`. No job has a file for it, so `base.ini` and `defaults.ini` are all there is.

## How they combine

- **The environment's file replaces whole sections.** A section that is in `<env>.ini` takes the place of the section of that name in `base.ini`. Nothing of the one in `base.ini` is left, so keys that the new section doesn't repeat are gone.
- **`defaults.ini` fills in keys, not sections.** When the section that is left lacks a key, or there is no such section, the key comes from the same section of `defaults.ini`. That is so for a section that a job reads as a whole, too: it gets the names that only `defaults.ini` has.
- **The code has the last word.** For a key that no file has, the call in the job may give a default: `cfg.number("retry", "factor", 2)`. Without one, the job stops with a `ConfigError`.

## How values are read

- Every value is a text until the job asks for it as a number, a yes or no, or a list with commas.
- A number has no unit. What it counts is up to the code that uses it, and the jobs don't agree.
- The parser turns the names of keys into lower case, not the names of sections. So the jobs turn what they look up into lower case first.
- `names("rule.")` gives the names of the sections that start with `rule.`, sorted as texts.
- `env:NAME` stands for the environment variable `NAME`. A job stops when it isn't set.
- A line that starts with `#` or `;` is a comment.

## Why we leave it

- Nobody could say what production ran with, short of starting Python.
- A misspelt key was ignored without a word.
- In March, a timeout meant as seconds was read as milliseconds.
