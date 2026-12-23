// A skill or a command that starts an agent of its own (`context: fork`): no Agent call carries its model, so where that is known to
// be outside the user's limits, the skill doesn't run.
import { join } from 'node:path'
import { definitionOf } from '../core/agents'
import { routeCall } from '../core/call'
import { isEffort } from '../core/levels'
import { isPlain } from '../core/text'
import { headOf, rootsOf } from './agents'
import type { Host, Place } from './machine'
import { aroundOf, look } from './scene'
import type { Hook, Look } from './scene'

/** What a skill's file says of how it runs. */
export type Skill = { forks: boolean; agent: string | null; model: string | null; effort: string | null }

/** The files a skill or a command of this name can lie in, the one Claude Code takes first (skills.md). */
async function filesOf(host: Host, place: Place, name: string): Promise<string[]> {
  if (!/^[\w.-]+(?::[\w.-]+)*$/.test(name) || name.includes('..')) return []
  const parts = name.split(':')
  const under = (folder: string, path: readonly string[]): string[] => [join(folder, 'skills', ...path, 'SKILL.md'), join(folder, 'commands', ...path.slice(0, -1), `${path.at(-1)}.md`)]
  if (parts.length > 1) {
    const roots = await rootsOf(host, place, parts[0]!)
    if (roots.length) return roots.flatMap(root => under(root, parts.slice(1)))
  }
  return [join(host.managed, '.claude'), place.config, ...place.near.map(folder => join(folder, '.claude'))].flatMap(folder => under(folder, parts))
}

async function skillOf(host: Host, place: Place, name: string): Promise<Skill | null> {
  for (const path of await filesOf(host, place, name)) {
    const text = await headOf(path)
    if (text === null) continue
    const head = /^\ufeff?---[^\S\n]*\n([^]*?)\n---/.exec(text)?.[1] ?? ''
    const value = (key: string): string | null => new RegExp(`^${key}:[ \\t]*(["']?)([\\w:.-]+)\\1[ \\t]*(?:#.*)?$`, 'm').exec(head)?.[2] ?? null
    // Its model and effort are written as an agent's file writes them.
    const { model, effort } = definitionOf(name, { source: 'plugin', description: null }, [{ path: `${name.split(':').at(-1)}.md`, text }])
    return { forks: value('context') === 'fork', agent: value('agent'), model: model ?? null, effort: isEffort(effort) ? effort : null }
  }
  return null
}

/** Why the agent a skill starts can't run, or null where it runs inside the limits or nothing tells where. */
async function outside(hook: Hook, found: Look, { agent, model }: Skill): Promise<string | null> {
  const { setup } = found
  const { cap, floor } = setup.input.options
  const type = agent ?? 'general-purpose'
  const toolInput = { subagent_type: type, prompt: '', description: '', ...(model ? { model } : {}) }
  const { answer, decision: { was } } = routeCall(setup, { agent: type, toolInput, definition: await found.define(type), kind: 'subagent', ...aroundOf(hook, found), last: null })
  if (answer?.deny !== undefined) return answer.deny
  const { reg } = setup
  const ran = was && (setup.runs().get(was) ?? was)
  const limit = cap && reg.stronger(ran, cap) ? `above the max_tier you set (${cap})` : floor && reg.stronger(floor, ran) ? `below the min_tier you set (${floor})` : null
  return limit && `Model Router: this skill starts an agent of its own on ${isPlain(ran) ? ran : 'another model'}, ${limit}, so it can't run. Another \`model\` in the skill's file lets it, or `
    + 'max_tier or min_tier in /config.'
}

/** What a skill's start brings: a refusal, and for one that runs in the conversation the effort it sets for the turn. */
export async function startsSkill(hook: Hook, name: string): Promise<string | null> {
  const skill = await skillOf(hook.host, hook.place, name)
  if (!skill) return null
  const found = await look(hook)
  const { mode, cap, floor } = found.world.options
  if (mode !== 'auto') return null
  if (skill.forks) return cap || floor ? outside(hook, found, skill) : null
  const { effort } = skill
  const prompt = hook.input.prompt_id
  if (effort && !hook.agentId && typeof prompt === 'string') await hook.store.edit(was => ({ ...was, turn: { prompt, effort } }))
  return null
}
