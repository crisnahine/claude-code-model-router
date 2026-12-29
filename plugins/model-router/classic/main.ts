// Where a company blocks mods, the plugin's settings hooks run this with Node.js, one process for each event: `router.mjs EVENT` with
// the hook's input on stdin. An error or a slow answer ends it with 1, and hook.sh has guard.sh hold the limits. So 0 always stands for an answer,
// also where it prints none. As `router.mjs FOLDER EVENT` it works in that folder, wherever it was started, and ends with 70 in place of 1. Any other
// end then says that no Node.js new enough came to run it.
import { homedir } from 'node:os'
import { dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { answer } from './events'
import { managedFolder } from './machine'
import type { Host } from './machine'

const LEFT = 1_000 // ms that an answer takes once a search is over
const DEADLINE = 5_000 // from the start of the process: before hook.sh ends it, which can't stop a `node` that is a script around the real one

const workFolder = process.argv.length > 3 ? process.argv[2] : undefined
if (workFolder) {
  if (parseInt(process.versions.node) < 18) process.exit(1)
  try { process.chdir(workFolder) } catch {} // it may be gone, and nearly every path a hook gets is whole
}

const host: Host = {
  env: process.env, platform: process.platform, uid: process.getuid?.() ?? null, managed: managedFolder(process.platform), home: homedir(),
  plugin: dirname(dirname(fileURLToPath(import.meta.url))), until: DEADLINE - LEFT,
}
let told: Promise<unknown> | undefined // the answer on its way out

function tell(out: unknown): void {
  if (out) told ??= new Promise(done => process.stdout.write(`${JSON.stringify(out)}\n`, done))
}

/** Ends the router before its work is done. An answer that is out counts all the same. */
async function giveUp(why: unknown): Promise<never> {
  process.stderr.write(`Model Router: ${why instanceof Error ? why.stack : why}\n`)
  await told
  process.exit(told ? 0 : workFolder ? 70 : 1)
}

const timer = setTimeout(giveUp, DEADLINE - performance.now(), 'no answer in time')
try {
  const parts: Buffer[] = []
  for await (const part of process.stdin) parts.push(part)
  tell(await answer(process.argv.at(-1) ?? '', JSON.parse(Buffer.concat(parts).toString('utf8')), host, Date.now(), tell))
} catch (error) {
  await giveUp(error)
}
clearTimeout(timer)
