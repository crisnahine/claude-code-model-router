// What the agents did, added up by day: how often each was called and changed, what it ran on, its tokens and its estimated cost.
import { EFFORTS, isEffort, LEVELS } from './levels'
import type { Level } from './levels'
import { plain } from './text'

type Counts = Readonly<Record<string, number>>
type AgentDay = {
  calls: number
  changed: number // calls that `isChanged` holds for, the refused ones among them
  levels: Counts
  efforts: Counts // the effort each run's last request carried
  ranOn: Counts
  priced: number // runs Claude Code gave an estimate for
  usd: number
}
export type Day = {
  agents: Readonly<Record<string, AgentDay>>
  runs: Counts // by model
  tokens: Counts
  redos: Counts // by the level each climbed from
  errors: number
  held: Readonly<Record<string, string>> // what a project's rule asked for an agent and didn't get, and why
  noPrice: readonly string[] // agents priced at another model's rates
  noEstimate: readonly string[]
  plan: boolean // a session was on a subscription
} & Asked
/** The requests of the main conversation and those that sorted its prompts, where the option session_routing is on, by model. */
export type Asked = { main: Counts; mainTokens: Counts; sorts: Counts; sortTokens: Counts }
export const NO_ASKED: Asked = { main: {}, mainTokens: {}, sorts: {}, sortTokens: {} }
export const NO_DAY: Day = { agents: {}, runs: {}, tokens: {}, redos: {}, errors: 0, held: {}, noPrice: [], noEstimate: [], plan: false, ...NO_ASKED }

export const NO_AGENT: AgentDay = { calls: 0, changed: 0, levels: {}, efforts: {}, ranOn: {}, priced: 0, usd: 0 }
const NAMES = 100 // agents or models kept for one day: their names come from files a repository can ship
const OTHERS = 'others'
const UNREPORTED = 'not reported'

const at = <T>(table: Readonly<Record<string, T>>, key: string): T | undefined => (Object.hasOwn(table, key) ? table[key] : undefined)
const keyIn = (table: object, name: string): string => (Object.hasOwn(table, name) || Object.keys(table).length < NAMES ? name : OTHERS)
function plus(table: Counts, name: string | null | undefined, more = 1): Counts {
  if (!name || !more) return table
  const key = keyIn(table, name)
  return { ...table, [key]: (at(table, key) ?? 0) + more }
}
const withName = (names: readonly string[], name: string): readonly string[] => (names.includes(name) || names.length >= NAMES ? names : [...names, name])

function forAgent(day: Day, agent: string, change: (was: AgentDay) => Partial<AgentDay>): Day {
  const key = keyIn(day.agents, plain(agent))
  const was = at(day.agents, key) ?? NO_AGENT
  return { ...day, agents: { ...day.agents, [key]: { ...was, ...change(was) } } }
}

type Called = { agent: string; level: Level | null; changed: boolean; redoes?: Level | null; held?: string | null }

/** One call the router saw. */
export function called(day: Day, { agent, level, changed, redoes, held }: Called): Day {
  const next = forAgent(day, agent, was => ({ calls: was.calls + 1, changed: was.changed + Number(changed), levels: plus(was.levels, level) }))
  return { ...next, redos: plus(day.redos, redoes), held: held ? { ...day.held, [keyIn(day.held, plain(agent))]: held } : day.held }
}

/** One agent's first stop, with the model and the effort its last request carried. */
export function finished(day: Day, agent: string, model: string | null, effort: string | null): Day {
  const ran = model ? plain(model) : UNREPORTED
  const next = forAgent(day, agent, was => ({ ranOn: plus(was.ranOn, ran), efforts: plus(was.efforts, isEffort(effort) ? effort : 'unset') }))
  return { ...next, runs: plus(day.runs, ran) }
}

/** An agent's figures so far, as Claude Code counts them: all its tokens by model, and its estimate in dollars. */
export type Spent = { tokens: Counts; usd: number | null; noPrice: boolean; plan: boolean }

/** What an agent used since `before`, its last figures on record. */
export function spent(day: Day, agent: string, now: Spent, before: Spent | null): Day {
  const tokens = Object.entries(now.tokens).reduce((all, [model, count]) =>
    plus(all, plain(model), Math.max(0, count - ((before && at(before.tokens, model)) ?? 0))), day.tokens)
  const name = plain(agent)
  if (now.usd === null) return { ...day, tokens, noEstimate: withName(day.noEstimate, name) }
  const [usd, isFirst] = [Math.max(0, now.usd - (before?.usd ?? 0)), (before?.usd ?? null) === null]
  const next = forAgent(day, agent, was => ({ usd: was.usd + usd, priced: was.priced + Number(isFirst) }))
  return { ...next, tokens, noPrice: now.noPrice ? withName(day.noPrice, name) : day.noPrice, plan: day.plan || now.plan }
}

/** One more request, with all its tokens. */
export const asked = (was: Asked, kind: 'main' | 'sorts', model: string, tokens: number): Asked =>
  ({ ...was, [kind]: plus(was[kind], plain(model)), ...(kind === 'main' ? { mainTokens: plus(was.mainTokens, plain(model), tokens) } : { sortTokens: plus(was.sortTokens, plain(model), tokens) }) })
export const withAsked = <T extends Asked>(day: T, { main, mainTokens, sorts, sortTokens }: Asked): T =>
  ({ ...day, main: summed(day.main, main), mainTokens: summed(day.mainTokens, mainTokens), sorts: summed(day.sorts, sorts), sortTokens: summed(day.sortTokens, sortTokens) })

export const failedOnce = (day: Day): Day => ({ ...day, errors: day.errors + 1 })

const summed = (a: Counts, b: Counts): Counts => Object.entries(b).reduce((all, [name, count]) => plus(all, name, count), a)
const isPriced = (day: Day, agent: string): boolean => {
  const { priced, usd } = at(day.agents, agent) ?? NO_AGENT
  return priced > 0 || usd > 0
}

/** Two days as one, but for the lists of names, which `together` bounds. */
function joined(a: Day, b: Day): Day {
  const { agents } = Object.entries(b.agents).reduce((all, [name, more]) => forAgent(all, name, was => ({
    calls: was.calls + more.calls, changed: was.changed + more.changed, priced: was.priced + more.priced, usd: was.usd + more.usd,
    levels: summed(was.levels, more.levels), efforts: summed(was.efforts, more.efforts), ranOn: summed(was.ranOn, more.ranOn) })), a)
  return { ...withAsked(a, b), agents, runs: summed(a.runs, b.runs), tokens: summed(a.tokens, b.tokens), redos: summed(a.redos, b.redos), errors: a.errors + b.errors,
    held: { ...a.held, ...b.held }, noPrice: [], noEstimate: [], plan: a.plan || b.plan }
}

type Named = 'held' | 'noPrice' | 'noEstimate'
/** Days as one. `more`: how many agents each of their lists leaves out. */
export type Days = Day & { more?: Readonly<Record<Named, number>> }
/** Several days as one, oldest first. A list names as many agents as in one day: those with the most calls, and of as many the latest. */
export function together(days: readonly Day[]): Days {
  const [day, newest, calls] = [days.reduce(joined, NO_DAY), [...days].reverse(), new Map<string, number>()]
  for (const { agents } of days) for (const [name, one] of Object.entries(agents)) calls.set(name, (calls.get(name) ?? 0) + one.calls)
  const ranked = (of: (one: Day) => readonly string[]): string[] => [...new Set(newest.flatMap(of))].sort((a, b) => (calls.get(b) ?? 0) - (calls.get(a) ?? 0))
  const [held, noPrice, noEstimate] = [ranked(one => Object.keys(one.held)), ranked(one => one.noPrice), ranked(one => one.noEstimate).filter(name => !isPriced(day, name))]
  const left = (names: readonly string[]): number => Math.max(0, names.length - NAMES)
  return { ...day, held: Object.fromEntries(held.slice(0, NAMES).map(name => [name, day.held[name]!])), noPrice: noPrice.slice(0, NAMES), noEstimate: noEstimate.slice(0, NAMES),
    more: { held: left(held), noPrice: left(noPrice), noEstimate: left(noEstimate) } }
}

type Rows = readonly (readonly [string, number])[]
const ordered = (table: Counts, order: readonly string[] = []): Rows =>
  Object.entries(table).sort(([a], [b]) => order.indexOf(a) - order.indexOf(b) || (a < b ? -1 : 1))
const EFFORT_ORDER = [...EFFORTS, 'unset']

export const USAGE_SCHEMA = 'model-router.usage/2'
/** The shape of that name. A new key keeps the version; removing or renaming one raises it. */
export function usageData(days: number, since: string | null, day: Days) {
  const agents = Object.entries(day.agents).sort(([, a], [, b]) => b.calls - a.calls)
  const rows = agents.filter(([agent]) => isPriced(day, agent)).sort(([, a], [, b]) => b.usd - a.usd).map(([agent, a]) => ({ agent, runs: a.priced, usd: a.usd }))
  const redos = ordered(day.redos, LEVELS)
  const { noPrice = 0, noEstimate = 0 } = day.more ?? {}
  const asked = (requests: Counts, tokens: Counts) => ordered(requests).map(([model, count]) => ({ model, requests: count, tokens: at(tokens, model) ?? 0 }))
  return {
    schema: USAGE_SCHEMA, days, ...(since ? { since } : {}),
    agents: agents.map(([agent, a]) => ({ agent, calls: a.calls, routed: a.changed, levels: Object.fromEntries(ordered(a.levels, LEVELS)),
      ran_on: Object.fromEntries(ordered(a.ranOn)), efforts: Object.fromEntries(ordered(a.efforts, EFFORT_ORDER)) })),
    ...(redos.length ? { redos: Object.fromEntries(redos) } : {}),
    models: [...new Set([...Object.keys(day.runs), ...Object.keys(day.tokens)])].sort()
      .map(model => ({ model, runs: at(day.runs, model) ?? 0, run_tokens: at(day.tokens, model) ?? null })),
    model_errors: day.errors, main: asked(day.main, day.mainTokens), sorting: asked(day.sorts, day.sortTokens),
    spend: { total_usd: rows.reduce((sum, row) => sum + row.usd, 0), rows, unknown_price: [...day.noPrice].sort(),
      no_estimate: day.noEstimate.filter(name => !isPriced(day, name)).sort(), subscription: day.plan,
      ...(noPrice || noEstimate ? { more: { unknown_price: noPrice, no_estimate: noEstimate } } : {}) },
  }
}

/** Two decimals, or three for spend that two would round to nothing. */
function dollars(usd: number): string {
  if (usd > 0 && usd < 0.005) return usd < 0.001 ? '<$0.001' : `$${usd.toFixed(3)}`
  return `$${usd.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}
const named = (names: readonly string[], more = 0): string => `${names.join(', ')}${more ? ` and ${more} more` : ''}`
const times = (table: Counts): string => Object.entries(table).sort(([, a], [, b]) => b - a).map(([name, count]) => `${name} x${count}`).join(', ') || '-'

const [ALL_ROWS, TOP] = [12, 10] // of more agents than the first, so many have a row of their own

export function usageText(days: number, since: string | null, day: Day): string {
  const { agents, redos, models, model_errors: errors, main, sorting, spend } = usageData(days, since, day)
  const [span, over] = days === 1 ? ['today', 'today'] : [`in the last ${days} days`, `over the last ${days} days`]
  if (!agents.length && !main.length) return `No activity recorded ${span}.`
  const count = (some: number): string => some.toLocaleString('en-US')
  const record = since ? ` (the record starts ${since})` : ''
  const own = !main.length ? [] : [`**Your conversations ${over}** with Session routing on${agents.length ? '' : record}`, '', '| Model | Requests | Tokens |', '| :- | -: | -: |',
    ...main.map(m => `| ${m.model} | ${count(m.requests)} | ${count(m.tokens)} |`), ...sorting.flatMap(m => ['', `Their prompts were sorted by ${m.requests === 1 ? '1 request' : `${count(m.requests)} requests`}, with ${count(m.tokens)} tokens on ${m.model}.`])]
  const session = ['', "The session's own cost and plan usage are in /usage."]
  if (!agents.length) return [...own, ...session].join('\n')
  const spent = new Map(spend.rows.map(row => [row.agent, row.usd]))
  const cost = (some: typeof agents): string => (some.some(a => spent.has(a.agent)) ? dollars(some.reduce((sum, a) => sum + (spent.get(a.agent) ?? 0), 0)) : '-')
  const row = (name: string, some: typeof agents): string =>
    `| ${name} | ${count(some.reduce((sum, a) => sum + a.calls, 0))} | ${count(some.reduce((sum, a) => sum + a.routed, 0))} | ${times(some.reduce<Counts>((all, a) => summed(all, a.ran_on), {}))} | ${cost(some)} |`
  const dearest = [...agents].sort((a, b) => (spent.get(b.agent) ?? -1) - (spent.get(a.agent) ?? -1)) // of as dear ones, those called most
  const top = agents.length > ALL_ROWS ? TOP : agents.length
  const [calls, changed] = [agents.reduce((sum, a) => sum + a.calls, 0), agents.reduce((sum, a) => sum + a.routed, 0)]
  const lines = [`**Agents ${over}**${record}`]
  if (spend.rows.length) {
    lines.push('', `**${dollars(spend.total_usd)} in all**, by Claude Code's own estimate and not the bill.`)
    if (spend.subscription) lines.push("A session in this window was on a subscription: usage inside the plan isn't billed in dollars.")
  }
  lines.push('', `${calls === 1 ? '1 call' : `${count(calls)} calls`}, ${count(changed)} of them changed or refused.`)
  if (models.length) {
    lines.push('', '| Model | Runs | Tokens |', '| :- | -: | -: |',
      ...[...models].sort((a, b) => b.runs - a.runs).map(m => `| ${m.model} | ${count(m.runs)} | ${m.run_tokens === null ? '-' : count(m.run_tokens)} |`))
  }
  lines.push('', '| Agent | Calls | Changed | Ran on | Est. cost |', '| :- | -: | -: | :- | -: |', ...dearest.slice(0, top).map(a => row(a.agent, [a])))
  if (top < agents.length) lines.push(row(`${agents.length - top} more`, dearest.slice(top)), '', `\`/model-router usage ${days} --json\` has a row for each.`)
  if (redos) lines.push('', `Second tries: ${count(Object.values(redos).reduce((sum, count) => sum + count, 0))}.`)
  if (errors) lines.push('', `Agent calls that failed with a model error: ${count(errors)}.`)
  if (spend.unknown_price.length) lines.push('', `Claude Code priced a model with no known price at another model's rates for: ${named(spend.unknown_price, spend.more?.unknown_price)}.`)
  if (spend.no_estimate.length) lines.push('', `Claude Code gives no estimate for these agents, such as workflow agents: ${named(spend.no_estimate, spend.more?.no_estimate)}.`)
  return [...lines, ...(own.length ? ['', ...own] : []), ...session].join('\n')
}
