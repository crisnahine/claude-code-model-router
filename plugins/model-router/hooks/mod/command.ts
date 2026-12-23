// The /model-router command: what the routing is and did, and this session's own switch.
import type { EngineInterface } from 'claude-code'
import { isNewer, PROJECT_FILE, USER_FILE } from '../core/config'
import { whyOut } from '../core/records'
import type { Marks } from '../core/records'
import { explainData, explainText, modelsData, modelsText, statusText, switchedText } from '../core/report'
import { switchesOf } from '../core/setup'
import { listed, plain } from '../core/text'
import { together, usageData, usageText } from '../core/usage'
import { setCheck } from './check'
import { edit, look, OWN, sceneOf } from './live'
import type { Live } from './live'
import { readMachine } from './machine'
import { dryCall, policyOf, standingOf } from './status'
import { mark, marksIn, usageOf } from './storage'
import { toggle } from './view'
import type { Desk } from './view'

export const COMMAND = 'model-router'
export const DESCRIPTION = "Shows Model Router's state, models and usage, or switches routing for this session"
export const ARGUMENTS = '[on | off | view | models | usage | explain | policy | check on | check off]'
const HELP = `Takes one of these, or nothing for the state:
- on, off: routing for this session
- view: opens or closes the view
- models [reset] [--json]: the models in use and what each last ran as; reset clears what earlier runs showed of them
- usage [days] [--json]: what the agents did, over 7 days or the number given
- explain [--agent NAME] [--model MODEL] [--effort EFFORT] [--json]: what one agent call would run on, and why
- policy: the level table
- check on, check off: the question a new session asks below the recommended setups`

const DAY = 86_400_000
const DAYS = 7
const MOST_DAYS = 36_500
const HELD_DAYS = 7 // how far back a project's asks that weren't followed are listed

export type Answer = { text: string; isSwitched: boolean }

const json = (data: unknown): string => JSON.stringify(data, null, 2)
const ignored = (words: readonly string[], command: string, takes: string): string =>
  (words.length ? `\n\nIgnored ${words.map(plain).join(' ')}: ${command} takes only ${takes}.` : '')

async function switchTo($: EngineInterface, live: Live, mode: 'auto' | 'off'): Promise<string> {
  await edit($, live, book => ({ ...book, switched: switchesOf(live.options).savedMode === mode ? null : mode }))
  return switchedText((await look($, live)).setup.input.options)
}

/** Clears what earlier runs showed of the models, and says what that changes. */
async function reset($: EngineInterface): Promise<string> {
  const before = await marksIn($)
  if (!Object.keys(before).length) return 'Nothing to clear: no earlier run has shown anything about a model.'
  await mark($, (): Marks => ({}))
  if (Object.keys(await marksIn($)).length) return "What earlier runs showed could not be cleared, since Claude Code didn't save the change. Run it again."
  const out = Object.keys(before).filter(name => whyOut(before, name, Date.now())).map(plain)
  return `Cleared what earlier runs showed about each model. ${out.length ? `${listed(out)} ${out.length > 1 ? 'are' : 'is'} no longer routed around.` : 'No model was routed around.'}`
}

async function models($: EngineInterface, live: Live, words: readonly string[], isJson: boolean): Promise<string> {
  const cleared = words.includes('reset') ? await reset($) : null
  const [{ setup, world, marks, now }, { files }] = await Promise.all([look($, live), readMachine($, live.seen, live.options)])
  const { held } = together((await usageOf($, now, HELD_DAYS)).map(([, day]) => day))
  const newer = [isNewer(files.user) && USER_FILE, isNewer(files.project) && PROJECT_FILE].filter(file => file !== false)
  const data = modelsData(setup, world.config, marks, now, held, newer)
  if (isJson) return json({ ...data, ...(cleared ? { cleared } : {}) })
  return `${cleared ? `${cleared}\n\n` : ''}${modelsText(world.options, data)}${ignored(words.filter(word => word !== 'reset'), 'models', 'reset and --json')}`
}

async function usage($: EngineInterface, words: readonly string[], isJson: boolean): Promise<string> {
  const typed = words.find(word => /^\d+$/.test(word) && Number(word) > 0)
  const days = Math.min(Number(typed ?? DAYS), MOST_DAYS)
  const now = Date.now()
  const from = new Date(now - (days - 1) * DAY).toISOString().slice(0, 10)
  const all = await usageOf($, now, MOST_DAYS)
  const [first] = all[0] ?? []
  const day = together(all.filter(([date]) => date >= from).map(([, one]) => one))
  const since = first && first > from ? first : null
  if (isJson) return json(usageData(days, since, day))
  return usageText(days, since, day) + ignored(words.filter(word => word !== typed), 'usage', 'a number of days and --json')
}

const FLAGS = ['agent', 'model', 'effort'] as const
type Named = Partial<Record<(typeof FLAGS)[number], string>>
/** The values the flags name, as `--agent NAME` or `--agent=NAME`, and the words that belong to none. */
function flagsIn(words: readonly string[]): { named: Named; rest: string[] } {
  const named: Named = {}
  const rest: string[] = []
  const all = words.flatMap(word => (/^--\w+=/.test(word) ? [word.slice(0, word.indexOf('=')), word.slice(word.indexOf('=') + 1)] : [word]))
  for (let at = 0; at < all.length; at++) {
    const flag = FLAGS.find(name => all[at] === `--${name}`)
    if (flag && all[at + 1]) named[flag] = all[++at]
    else rest.push(all[at]!)
  }
  return { named, rest }
}

async function explain($: EngineInterface, live: Live, words: readonly string[], isJson: boolean): Promise<string> {
  const { named: { agent = 'general-purpose', model, effort }, rest } = flagsIn(words)
  const { setup, around } = await sceneOf($, live, [agent])
  const call = dryCall(around, agent, { ...(model ? { model } : {}), ...(effort ? { effort } : {}) })
  if (isJson) return json(explainData(setup, call))
  const isKnown = live.offers.has(agent) || OWN.includes(agent) || agent === 'general-purpose'
  const unknown = isKnown ? '' : `\n\nClaude Code names its agents to the router with a session's first request, and ${plain(agent)} isn't among those so far, so its own model and tools don't count here.`
  return explainText(setup, call) + unknown + ignored(rest, 'explain', '--agent, --model, --effort and --json')
}

/** Answers `/model-router ARGS`. */
export async function runCommand($: EngineInterface, live: Live, desk: Desk, args: string): Promise<Answer> {
  const [first = '', ...more] = args.trim().split(/\s+/)
  const [word, isJson, rest] = [first.toLowerCase(), more.includes('--json'), more.filter(other => other !== '--json')]
  const says = (text: string, isSwitched = false): Answer => ({ text, isSwitched })
  if (word === '') {
    const { setup, line, running, isSeen } = await standingOf($, live)
    return says(statusText(line, setup.input.options, running, isSeen))
  }
  if (word === 'models') return says(await models($, live, rest, isJson))
  if (word === 'usage') return says(await usage($, rest, isJson))
  if (word === 'explain') return says(await explain($, live, rest, isJson))
  const [to = ''] = rest.map(other => other.toLowerCase())
  if (word === 'check' && rest.length === 1 && (to === 'on' || to === 'off')) return says(await setCheck($, to === 'on' ? 'ask' : 'off'))
  if (more.length) return says(HELP)
  if (word === 'on' || word === 'off') return says(await switchTo($, live, word === 'on' ? 'auto' : 'off'), true)
  if (word === 'policy') return says(await policyOf($, live))
  if (word === 'view') return says(await toggle($, desk))
  return says(HELP)
}
