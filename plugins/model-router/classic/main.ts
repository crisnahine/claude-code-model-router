// Where a company blocks mods, the plugin's settings hooks run this with Node.js, one process for each event: `router.mjs EVENT` with
// the hook's input on stdin. An error or a slow answer ends it with 1, and hook.sh has guard.sh hold the limits.
import { homedir } from 'node:os'
import { dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { answer } from './events'
import { managedFolder } from './machine'
import type { Host } from './machine'

const DEADLINE = 5_000 // from the start of the process: before hook.sh ends it, which can't stop a `node` that is a script around the real one

const host: Host = {
  env: process.env, platform: process.platform, uid: process.getuid?.() ?? null, managed: managedFolder(process.platform), home: homedir(),
  plugin: dirname(dirname(fileURLToPath(import.meta.url))),
}

function giveUp(why: unknown): never {
  process.stderr.write(`Model Router: ${why instanceof Error ? why.stack : why}\n`)
  process.exit(1)
}

const timer = setTimeout(giveUp, DEADLINE - performance.now(), 'no answer in time')
try {
  const parts: Buffer[] = []
  for await (const part of process.stdin) parts.push(part)
  const out = await answer(process.argv[2] ?? '', JSON.parse(Buffer.concat(parts).toString('utf8')), host)
  if (out) process.stdout.write(`${JSON.stringify(out)}\n`)
} catch (error) {
  giveUp(error)
}
clearTimeout(timer)
