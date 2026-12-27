#!/usr/bin/env node
import { main } from "../src/main.js";

const today = new Date().toLocaleDateString("sv-SE", { timeZone: "Europe/Dublin" });
process.exitCode = main(process.argv.slice(2), {
  today,
  out: (text) => process.stdout.write(text),
  err: (text) => process.stderr.write(text),
});
