#!/usr/bin/env node
// Runs one job: node bin/job.js reorder. The crontab in docs/operations.md does it.
import { runJob } from "../src/jobs/runner.js";
import { Mailer } from "../src/outbox.js";
import { Store } from "../src/store.js";

const { STOREROOM_DATA, MAIL_HOST, MAIL_PORT = "25", MAIL_FROM } = process.env;
const store = await Store.open(STOREROOM_DATA);
const mailer = new Mailer({ host: MAIL_HOST, port: Number(MAIL_PORT), from: MAIL_FROM });
await runJob(process.argv[2], { store, mailer, clock: { now: () => new Date() } });
