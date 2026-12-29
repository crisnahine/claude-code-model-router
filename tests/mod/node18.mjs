// The loader for node18.sh. An older Node.js resolves no import that leaves its extension out and takes no `with`. Its test runner has no `after`, `afterEach`
// and `mock`.
import { readFileSync } from 'node:fs'

const at = (url, format = 'module') => ({ url, format, shortCircuit: true })
const made = text => at(`data:text/javascript,${encodeURIComponent(text)}`)
const RUNNER = `import { test } from 'node:test'
const undo = []
export { test }
export const after = run => process.on('exit', run)
export const afterEach = () => {} // for play.ts, whose sessions none of these tests plays
export const mock = {
  method(of, name, run) {
    const was = of[name]
    undo.push(() => { of[name] = was })
    of[name] = run
  },
  restoreAll: () => { while (undo.length) undo.pop()() },
}`

export async function resolve(specifier, context, next) {
  if (specifier === 'claude-code') return made('export const update = null') // the mod loads and none of these tests runs it
  if (specifier === 'node:test' && !context.parentURL.startsWith('data:')) return made(RUNNER)
  if (specifier.startsWith('node:')) return at(specifier, 'builtin') // 18.0.0 finds none from a data: URL
  if (!/^\.{1,2}\//.test(specifier)) return next(specifier, context, next)
  const url = new URL(specifier, context.parentURL)
  return url.pathname.endsWith('.json') ? made(`export default ${readFileSync(url, 'utf8')}`) : at(`${url.href.replace(/\.ts$/, '')}.mjs`)
}
