/** Take the wrapping off what a scanner sent (docs/scanners.md). */
export function unwrap(raw) {
  // Whatever isn't printable was put there by the scanner.
  const text = raw.replace(/[\x00-\x1f\x7f]/g, "").trim();
  return text.replace(/^\][A-Za-z][0-9]/, "");
}
