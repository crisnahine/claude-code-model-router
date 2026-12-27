/** Take the wrapping off what a scanner sent (docs/scanners.md). The separators of the code are no wrapping. */
export function unwrap(raw) {
  return raw
    .replace(/^\x02/, "")
    .replace(/[\x03\r\n]+$/, "")
    .replace(/^\][A-Za-z][0-9]/, "");
}
