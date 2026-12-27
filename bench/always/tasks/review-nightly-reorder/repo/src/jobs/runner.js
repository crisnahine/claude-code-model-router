import { reorder } from "../reorder/run.js";
import { lowStock } from "./low-stock.js";
import { monthlySpend } from "./monthly-spend.js";

/** The jobs by the names that the crontab in docs/operations.md uses. */
const JOBS = { "low-stock": lowStock, "monthly-spend": monthlySpend, reorder };

export async function runJob(name, services) {
  if (!Object.hasOwn(JOBS, name)) throw new Error(`no such job: ${name}, there are ${Object.keys(JOBS).join(", ")}`);
  return JOBS[name](services);
}
