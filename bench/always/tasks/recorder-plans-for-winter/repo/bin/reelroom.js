#!/usr/bin/env node
import { readFileSync } from 'node:fs';
import { PlanError } from '../reelroom/errors.js';
import { readPlan } from '../reelroom/plan.js';
import { week } from '../reelroom/show.js';

const [command, ...files] = process.argv.slice(2);
if (!['check', 'show'].includes(command) || !files.length) {
  console.error('usage: reelroom check|show PLAN-FILE...');
  process.exit(2);
}
for (const file of files) {
  try {
    const jobs = readPlan(readFileSync(file, 'utf8'));
    if (command === 'check') console.log(`${file}: ${jobs.length} jobs`);
    else for (const line of week(jobs)) console.log(line);
  } catch (error) {
    if (!(error instanceof PlanError)) throw error;
    console.error(`${file}, ${error.message}`);
    process.exitCode = 1;
  }
}
