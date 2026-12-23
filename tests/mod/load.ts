import { registerHooks } from 'node:module'

// Node resolves no import without its extension, and Claude Code's check refuses one that ends in .ts.
// `claude-code` is a module only inside Claude Code, so one stands in with the one function the mod takes from it.
const ENGINE = `export async function update($, ref, change, options) {
  for (let tries = 0; tries < 64; tries++) {
    const { value, version } = await $.state.get(ref)
    const next = change(value)
    if ((await $.state.set(ref, next, { ifVersion: version, ...options })).isSet) return next
  }
  throw new Error('update: written by another every time')
}`
registerHooks({
  resolve(specifier, context, next) {
    if (specifier === 'claude-code') return { url: `data:text/javascript,${encodeURIComponent(ENGINE)}`, shortCircuit: true }
    try {
      return next(specifier, context)
    } catch (error) {
      if (!/^\.{1,2}\/.*\/?[^./]+$/.test(specifier)) throw error
      return next(`${specifier}.ts`, context)
    }
  },
})

export const { register } = await import('../../plugins/model-router/hooks/router.ts')
