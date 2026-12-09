import { registerHooks } from 'node:module'

// Node resolves no import without its extension, and Claude Code's check refuses one that ends in .ts.
registerHooks({
  resolve(specifier, context, next) {
    try {
      return next(specifier, context)
    } catch (error) {
      if (!/^\.{1,2}\/.*\/?[^./]+$/.test(specifier)) throw error
      return next(`${specifier}.ts`, context)
    }
  },
})

export const { register } = await import('../../plugins/model-router/hooks/router.ts')
