# Changes

## Unreleased

- `GET /health` reports each dependency, and answers with 503 when a required one is down or hangs. It keeps an answer for 10
  seconds. `lanebook release` takes a new version that is `degraded`.
- A pass can be checked in at another pool than the one that sold it.
- `lanebook day` prints the lanes in their order in the water, not by the alphabet.

## 2.8.0, 9 November 2026

- `lanebook doctor` asks each dependency once and prints what it says. We used to look at five web pages for that.
- The settings name the dependencies, with a time limit for each. Only `doctor` reads them so far.
- The new lockers are in the settings, switched off. They come in February.

## 2.7.2, 12 October 2026

- A booking that is cancelled less than two hours before its start stays on the bill. It said so on the web page and wasn't
  so.
- Kiosks get a 409 instead of a 500 when two people take the last place at the same moment.

## 2.7.0, 21 September 2026

- Passes with ten visits. The turnstile takes one visit off, at most one each day.
- Lanes for clubs: nobody else can book them.

## 2.6.0, 8 June 2026

- `lanebook release` waits until the new version answers before the old one is stopped.
- Prices by age. Whoever is under 16 or over 65 pays the reduced price.
