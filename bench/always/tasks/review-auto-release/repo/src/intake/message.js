import { Refused } from "../errors.js";
import { TESTS } from "../tests.js";

function test(name) {
  if (!Object.hasOwn(TESTS, name)) throw new Refused(400, `there is no test ${name}`);
  return name;
}

/** Read one line of an analyser (docs/analysers.md). */
export function readMessage(line) {
  const [kind, analyser, ...rest] = line.split("|");
  if (kind === "RES" && rest.length === 4) {
    const [sample, name, value, flag] = rest;
    return { kind: "result", analyser, sample, test: test(name), value, flag };
  }
  if (kind === "CTL" && rest.length === 2 && ["PASS", "FAIL"].includes(rest[1])) {
    return { kind: "control", analyser, test: test(rest[0]), passed: rest[1] === "PASS" };
  }
  throw new Refused(400, `can't read the message ${line}`);
}
