// The /model-router command: what the routing is and did, and this session's own switch.
import type { EngineInterface } from 'claude-code'
import { isNewer, PROJECT_FILE, USER_FILE } from '../core/config'
import { EFFORTS, isEffort } from '../core/levels'
import { explainData, explainText, HELD_DAYS, modelsData, modelsText, statusText } from '../core/report'
import { plain } from '../core/text'
import { together, usageData, usageText } from '../core/usage'
import { reset, switchTo } from './actions'
import { toggle } from './board'
import type { Desk } from './board'
import { setCheck } from './check'
import { look, offerOf, optionsAt, sceneOf } from './live'
import type { Live } from './live'
import { readMachine } from './machine'
import { dryCall, policyOf, standingOf } from './status'
import { dayOf, usageOf } from './storage'

export const COMMAND = 'model-router'
export const DESCRIPTION = "Shows Model Router's state, models and usage, or switches routing for this session"
export const ARGUMENTS = '[on | off | view | models | usage | explain | policy | check on | check off]'
const HELP = `\`/model-router\` alone says how the routing stands. With one of these it does more:

| | |
| :- | :- |
| \`on\`, \`off\` | routing for this session |
| \`view\` | opens or closes the view |
| \`usage [days]\` | what the agents did and cost, over 7 days or the number given |
| \`models [reset]\` | the models in use; reset clears what earlier runs showed of them |
| \`explain\` | what one agent call would run on, and why: \`--agent NAME\`, \`--model MODEL\` and \`--effort EFFORT\` say which call |
| \`policy\` | the limits, what each agent runs on, and the guide Claude chooses a model by |
| \`check on\`, \`check off\` | the question a new session asks below the recommended setups |

usage, models and explain also take \`--json\`.`

const DAYS = 7
const MOST_DAYS = 36_500

export type Answer = { text: string; isSwitched: boolean } // `isSwitched`: what the pane shows changed with it

const json = (data: unknown): string => JSON.stringify(data, null, 2)
const ignored = (words: readonly string[], command: string, takes: string): string =>
  (words.length ? `\n\nIgnored ${words.map(plain).join(' ')}: ${command} takes only ${takes}.` : '')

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
  const from = dayOf(now, days - 1)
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
  const { named: { agent = 'general-purpose', model, effort: typed }, rest } = flagsIn(words)
  const effort = isEffort(typed) ? typed : null
  const { setup, around } = await sceneOf($, live, [agent])
  const call = dryCall(around, agent, { ...(model ? { model } : {}), ...(effort ? { effort } : {}) })
  const isKnown = !!offerOf(live, agent)
  if (isJson) return json({ ...explainData(setup, call), agent_known: isKnown })
  const unknown = isKnown ? '' : "A model in this agent's own file isn't counted here: "
    + `${live.offers.size ? 'the latest request offered no agent of this name' : 'no request has gone out since this session opened or an option changed'}.\n\n`
  return unknown + explainText(setup, call) + ignored(typed && !effort ? [...rest, '--effort', typed] : rest, 'explain', `--agent, --model, --effort (${EFFORTS.join(', ')}) and --json`)
}

/** Answers `/model-router ARGS`. */
export async function runCommand($: EngineInterface, live: Live, desk: Desk, args: string): Promise<Answer> {
  const [first = '', ...more] = args.trim().split(/\s+/)
  const [word, isJson, rest] = [first.toLowerCase(), more.includes('--json'), more.filter(other => other !== '--json')]
  const says = (text: string, isSwitched = false): Answer => ({ text, isSwitched })
  if (word === '') {
    const { setup, about, running, isSeen } = await standingOf($, live)
    return says(statusText(setup, about, live.book.tally, running, isSeen, await optionsAt($)))
  }
  if (word === 'models') return says(await models($, live, rest, isJson), rest.includes('reset'))
  if (word === 'usage') return says(await usage($, rest, isJson))
  if (word === 'explain') return says(await explain($, live, rest, isJson))
  const noSuch = `There is no \`/model-router ${[first, ...more].map(plain).join(' ')}\`.\n\n${HELP}`
  const [to = ''] = rest.map(other => other.toLowerCase())
  if (word === 'check' && rest.length === 1 && (to === 'on' || to === 'off')) return says(await setCheck($, to === 'on' ? 'ask' : 'off'))
  if (more.length) return says(noSuch)
  if (word === 'on' || word === 'off') return says(await switchTo($, live, word === 'on' ? 'auto' : 'off'), true)
  if (word === 'policy') return says(await policyOf($, live))
  if (word === 'view') return says(await toggle($, desk))
  return says(word === 'help' ? HELP : noSuch)
}
